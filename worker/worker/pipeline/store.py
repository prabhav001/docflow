"""Replace a document's chunks and mark it READY in one fenced transaction."""

from sqlalchemy import Engine, text

from worker.claim import Claim
from worker.pipeline.chunk import Chunk
from worker.pipeline.errors import LeaseLost


def _vector(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.7f}" for v in values) + "]"


def store(
    engine: Engine,
    job: Claim,
    chunks: list[Chunk],
    vectors: list[list[float]],
    page_count: int,
) -> None:
    with engine.begin() as conn:
        # Lock the row first: nobody can take the lease while we are writing.
        owner = conn.execute(
            text("SELECT lease_owner FROM documents WHERE id = :id FOR UPDATE"),
            {"id": job.document_id},
        ).scalar_one_or_none()
        if owner != job.owner:
            raise LeaseLost
        conn.execute(text("DELETE FROM chunks WHERE document_id = :id"), {"id": job.document_id})
        if chunks:
            conn.execute(
                text(
                    "INSERT INTO chunks (document_id, workspace_id, page, ordinal, text, embedding)"
                    " VALUES (:document_id, :workspace_id, :page, :ordinal, :text, "
                    "CAST(:embedding AS vector))"
                ),
                [
                    {
                        "document_id": job.document_id,
                        "workspace_id": job.workspace_id,
                        "page": chunk.page,
                        "ordinal": chunk.ordinal,
                        "text": chunk.text,
                        "embedding": _vector(vector),
                    }
                    for chunk, vector in zip(chunks, vectors, strict=True)
                ],
            )
        conn.execute(
            text(
                "UPDATE documents SET status = 'READY', page_count = :pages, error_code = NULL, "
                "lease_owner = NULL, lease_expires_at = NULL, updated_at = now() WHERE id = :id"
            ),
            {"id": job.document_id, "pages": page_count},
        )
        conn.execute(
            text(
                "UPDATE processing_attempts SET finished_at = now(), outcome = 'ready' "
                "WHERE id = :row"
            ),
            {"row": job.attempt_row},
        )
