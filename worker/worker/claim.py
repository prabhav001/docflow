"""Lease-based claim: what makes duplicate and concurrent deliveries harmless (ADR-0003).

Every claim gets a unique owner token. All later writes are conditional on still
holding that token (fencing), so a worker that stalled past its lease cannot
overwrite the work of the worker that took over.
"""

import enum
import uuid
from dataclasses import dataclass

from sqlalchemy import Engine, create_engine, text


def make_engine(database_url: str) -> Engine:
    url = database_url.replace("postgresql+asyncpg://", "postgresql+psycopg://")
    return create_engine(url, pool_pre_ping=True, pool_size=2, max_overflow=2)


@dataclass(frozen=True)
class Claim:
    document_id: uuid.UUID
    workspace_id: uuid.UUID
    owner: str
    attempt: int
    attempt_row: int
    s3_key: str
    content_type: str
    sha256: str


class Unclaimed(enum.Enum):
    MISSING = "missing"  # deleted, or never existed
    FINISHED = "finished"  # already READY/FAILED: this delivery is a duplicate
    BUSY = "busy"  # another worker holds a live lease


def claim(engine: Engine, document_id: uuid.UUID, worker_id: str, lease: int) -> Claim | Unclaimed:
    owner = f"{worker_id}:{uuid.uuid4().hex[:12]}"
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "UPDATE documents SET status = 'PROCESSING', lease_owner = :owner, "
                "lease_expires_at = now() + make_interval(secs => :lease), "
                "attempts = attempts + 1, updated_at = now() "
                "WHERE id = :id AND (status = 'QUEUED' "
                "  OR (status = 'PROCESSING' AND lease_expires_at < now())) "
                "RETURNING workspace_id, s3_key, content_type, sha256, attempts"
            ),
            {"id": document_id, "owner": owner, "lease": lease},
        ).one_or_none()
        if row is None:
            status = conn.execute(
                text("SELECT status FROM documents WHERE id = :id"), {"id": document_id}
            ).scalar_one_or_none()
            if status is None:
                return Unclaimed.MISSING
            return Unclaimed.BUSY if status == "PROCESSING" else Unclaimed.FINISHED
        attempt_row = conn.execute(
            text(
                "INSERT INTO processing_attempts (document_id, attempt, worker_id) "
                "VALUES (:id, :attempt, :worker) RETURNING id"
            ),
            {"id": document_id, "attempt": row.attempts, "worker": worker_id},
        ).scalar_one()
    return Claim(
        document_id=document_id,
        workspace_id=row.workspace_id,
        owner=owner,
        attempt=row.attempts,
        attempt_row=attempt_row,
        s3_key=row.s3_key,
        content_type=row.content_type,
        sha256=row.sha256,
    )


def extend(engine: Engine, job: Claim, lease: int) -> bool:
    """Heartbeat. False means the lease is lost."""
    with engine.begin() as conn:
        result = conn.execute(
            text(
                "UPDATE documents SET lease_expires_at = now() + make_interval(secs => :lease) "
                "WHERE id = :id AND lease_owner = :owner AND status = 'PROCESSING'"
            ),
            {"id": job.document_id, "owner": job.owner, "lease": lease},
        )
    return result.rowcount == 1


def _end(
    engine: Engine, job: Claim, status: str, code: str | None, outcome: str, error: str
) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE documents SET status = :status, error_code = :code, lease_owner = NULL, "
                "lease_expires_at = NULL, updated_at = now() "
                "WHERE id = :id AND lease_owner = :owner"
            ),
            {"id": job.document_id, "owner": job.owner, "status": status, "code": code},
        )
        conn.execute(
            text(
                "UPDATE processing_attempts SET finished_at = now(), outcome = :outcome, "
                "error = :error WHERE id = :row"
            ),
            {"row": job.attempt_row, "outcome": outcome, "error": error[:1000]},
        )


def fail(engine: Engine, job: Claim, error_code: str, error: str) -> None:
    _end(engine, job, "FAILED", error_code, "failed", error)


def release(engine: Engine, job: Claim, error: str) -> None:
    """Give the document back after a transient error so a retry can claim it."""
    _end(engine, job, "QUEUED", None, "retry", error)
