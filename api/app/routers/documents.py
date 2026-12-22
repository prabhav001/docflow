import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.schemas import (
    AttemptOut,
    DocumentDetail,
    DocumentOut,
    DocumentPage,
    DocumentStatus,
)
from app.security.deps import Editor, SessionDep, Viewer
from app.services import documents as service
from app.storage import Storage, get_storage

router = APIRouter(prefix="/v1/documents", tags=["documents"])
StorageDep = Annotated[Storage, Depends(get_storage)]


@router.get("")
async def list_documents(
    ctx: Viewer,
    session: SessionDep,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> DocumentPage:
    items, next_cursor = await service.list_documents(session, ctx, status_filter, cursor, limit)
    return DocumentPage(
        items=[DocumentOut.model_validate(d) for d in items], next_cursor=next_cursor
    )


@router.get("/{document_id}")
async def get_document(document_id: uuid.UUID, ctx: Viewer, session: SessionDep) -> DocumentDetail:
    document = await service.get_document(session, ctx, document_id)
    history = await service.attempts(session, document.id)
    return DocumentDetail(
        **DocumentOut.model_validate(document).model_dump(),
        history=[AttemptOut.model_validate(a) for a in history],
    )


@router.post("/{document_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_document(
    document_id: uuid.UUID, ctx: Editor, session: SessionDep, storage: StorageDep
) -> DocumentOut:
    document = await service.retry(session, storage, ctx, document_id)
    return DocumentOut.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID, ctx: Editor, session: SessionDep, storage: StorageDep
) -> None:
    await service.delete_document(session, storage, ctx, document_id)
