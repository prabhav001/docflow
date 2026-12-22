import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response, status

from app.models import Document
from app.schemas import DocumentOut, UploadRequest, UploadResponse, UploadTarget
from app.security.deps import Editor, SessionDep, SettingsDep
from app.services import documents as service
from app.storage import Storage, get_storage

router = APIRouter(prefix="/v1/uploads", tags=["uploads"])
StorageDep = Annotated[Storage, Depends(get_storage)]


def _target(storage: Storage, document: Document) -> UploadTarget | None:
    if document.status != "PENDING_UPLOAD":
        return None
    signed = storage.presign_upload(document.s3_key, document.content_type, document.size_bytes)
    return UploadTarget(url=signed.url, fields=signed.fields)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_upload(
    body: UploadRequest,
    response: Response,
    ctx: Editor,
    session: SessionDep,
    settings: SettingsDep,
    storage: StorageDep,
    idempotency_key: Annotated[str | None, Header(max_length=200)] = None,
) -> UploadResponse:
    """Register a file and get a pre-signed POST to send it straight to object storage."""
    document, created = await service.create_upload(session, settings, ctx, body, idempotency_key)
    if not created:
        response.status_code = status.HTTP_200_OK
    return UploadResponse(
        document=DocumentOut.model_validate(document), upload=_target(storage, document)
    )


@router.post("/{document_id}/complete", status_code=status.HTTP_202_ACCEPTED)
async def complete_upload(
    document_id: uuid.UUID, ctx: Editor, session: SessionDep, storage: StorageDep
) -> DocumentOut:
    """Confirm the upload and queue processing. Safe to call more than once."""
    document = await service.complete_upload(session, storage, ctx, document_id)
    return DocumentOut.model_validate(document)
