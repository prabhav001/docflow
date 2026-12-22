"""Document lifecycle. Every query here is filtered by the caller's workspace id."""

import base64
import binascii
import hashlib
import uuid
from datetime import datetime

import structlog
from docflow_contracts import ProcessDocument
from docflow_contracts.tracing import current_traceparent
from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import Problem
from app.models import Document, IdempotencyKey, Outbox, ProcessingAttempt, Workspace
from app.schemas import UploadRequest
from app.security.deps import WorkspaceContext
from app.services.workspaces import used_bytes
from app.storage import Storage

log = structlog.get_logger()
TOPIC = "document.process"


def object_key(workspace_id: uuid.UUID, document_id: uuid.UUID) -> str:
    return f"ws/{workspace_id}/docs/{document_id}/original"


def _enqueue(session: AsyncSession, document: Document) -> None:
    """Write the job in the caller's transaction (transactional outbox, ADR-0002)."""
    message = ProcessDocument(
        message_id=uuid.uuid4(),
        document_id=document.id,
        workspace_id=document.workspace_id,
        trace_parent=current_traceparent(),
    )
    session.add(Outbox(topic=TOPIC, payload=message.model_dump(mode="json")))


async def get_document(
    session: AsyncSession, ctx: WorkspaceContext, document_id: uuid.UUID, lock: bool = False
) -> Document:
    query = select(Document).where(
        Document.id == document_id, Document.workspace_id == ctx.workspace_id
    )
    if lock:
        query = query.with_for_update()
    document = await session.scalar(query)
    if document is None:
        raise Problem(404, "document_not_found", "Document not found")
    return document


async def create_upload(
    session: AsyncSession,
    settings: Settings,
    ctx: WorkspaceContext,
    request: UploadRequest,
    idempotency_key: str | None,
) -> tuple[Document, bool]:
    """Return (document, created). The caller signs an upload if it is PENDING_UPLOAD."""
    if request.size_bytes > settings.max_upload_mb * 1024 * 1024:
        raise Problem(413, "file_too_large", f"Files are limited to {settings.max_upload_mb} MB")
    request_hash = hashlib.sha256(request.model_dump_json().encode()).hexdigest()

    # One upload request per workspace at a time, so quota and dedupe checks cannot race.
    workspace = await session.scalar(
        select(Workspace).where(Workspace.id == ctx.workspace_id).with_for_update()
    )
    assert workspace is not None

    if idempotency_key:
        previous = await session.get(IdempotencyKey, (ctx.workspace_id, idempotency_key))
        if previous:
            if previous.request_hash != request_hash:
                raise Problem(
                    422,
                    "idempotency_key_reused",
                    "Idempotency-Key was already used for a different request",
                )
            return await get_document(session, ctx, previous.document_id), False

    document = await session.scalar(
        select(Document).where(
            Document.workspace_id == ctx.workspace_id, Document.sha256 == request.sha256
        )
    )
    created = document is None
    if document is None:
        if await used_bytes(session, ctx.workspace_id) + request.size_bytes > workspace.quota_bytes:
            raise Problem(413, "quota_exceeded", "Workspace storage quota exceeded")
        document_id = uuid.uuid4()
        document = Document(
            id=document_id,
            workspace_id=ctx.workspace_id,
            uploaded_by=ctx.user_id,
            filename=request.filename,
            content_type=request.content_type,
            size_bytes=request.size_bytes,
            sha256=request.sha256,
            s3_key=object_key(ctx.workspace_id, document_id),
            status="PENDING_UPLOAD",
        )
        session.add(document)
        await session.flush()
    elif document.status == "FAILED":
        # Uploading a failed file again is the natural way to say "try once more".
        document.status = "PENDING_UPLOAD"
        document.error_code = None
        document.attempts = 0
        document.filename = request.filename
        document.content_type = request.content_type
        document.size_bytes = request.size_bytes

    if idempotency_key:
        session.add(
            IdempotencyKey(
                workspace_id=ctx.workspace_id,
                key=idempotency_key,
                request_hash=request_hash,
                document_id=document.id,
            )
        )
    await session.commit()
    await session.refresh(document)
    return document, created


async def complete_upload(
    session: AsyncSession, storage: Storage, ctx: WorkspaceContext, document_id: uuid.UUID
) -> Document:
    document = await get_document(session, ctx, document_id, lock=True)
    if document.status == "FAILED":
        raise Problem(409, "document_failed", "Retry the document or upload it again")
    if document.status != "PENDING_UPLOAD":
        return document  # already confirmed: calling twice is harmless
    size = await storage.object_size(document.s3_key)
    if size is None:
        raise Problem(409, "object_missing", "The file has not been uploaded yet")
    if size != document.size_bytes:
        raise Problem(409, "size_mismatch", "Uploaded size differs from the declared size")
    document.status = "QUEUED"
    _enqueue(session, document)
    await session.commit()
    await session.refresh(document)
    return document


async def retry(
    session: AsyncSession, storage: Storage, ctx: WorkspaceContext, document_id: uuid.UUID
) -> Document:
    document = await get_document(session, ctx, document_id, lock=True)
    if document.status != "FAILED":
        raise Problem(409, "not_failed", "Only failed documents can be retried")
    if await storage.object_size(document.s3_key) is None:
        raise Problem(409, "object_missing", "Upload the file again")
    document.status = "QUEUED"
    document.error_code = None
    document.attempts = 0
    _enqueue(session, document)
    await session.commit()
    await session.refresh(document)
    return document


async def delete_document(
    session: AsyncSession, storage: Storage, ctx: WorkspaceContext, document_id: uuid.UUID
) -> None:
    document = await get_document(session, ctx, document_id, lock=True)
    key = document.s3_key
    await session.delete(document)  # chunks and attempts cascade
    await session.commit()
    log.info("document.deleted", document_id=str(document_id), user_id=str(ctx.user_id))
    try:
        await storage.delete(key)
    except Exception:
        log.exception("document.object_delete_failed", s3_key=key)


def encode_cursor(document: Document) -> str:
    raw = f"{document.created_at.isoformat()}|{document.id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        created, _, document_id = base64.urlsafe_b64decode(cursor).decode().partition("|")
        return datetime.fromisoformat(created), uuid.UUID(document_id)
    except (ValueError, binascii.Error):
        raise Problem(422, "invalid_cursor", "Invalid cursor") from None


async def list_documents(
    session: AsyncSession,
    ctx: WorkspaceContext,
    status: str | None,
    cursor: str | None,
    limit: int,
) -> tuple[list[Document], str | None]:
    query = select(Document).where(Document.workspace_id == ctx.workspace_id)
    if status:
        query = query.where(Document.status == status)
    if cursor:
        query = query.where(tuple_(Document.created_at, Document.id) < decode_cursor(cursor))
    query = query.order_by(Document.created_at.desc(), Document.id.desc()).limit(limit + 1)
    rows = list(await session.scalars(query))
    if len(rows) > limit:
        return rows[:limit], encode_cursor(rows[limit - 1])
    return rows, None


async def attempts(session: AsyncSession, document_id: uuid.UUID) -> list[ProcessingAttempt]:
    return list(
        await session.scalars(
            select(ProcessingAttempt)
            .where(ProcessingAttempt.document_id == document_id)
            .order_by(ProcessingAttempt.id)
        )
    )
