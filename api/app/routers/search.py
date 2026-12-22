import asyncio
from typing import Annotated

from docflow_contracts.embedding import Embedder, get_embedder
from fastapi import APIRouter, Depends, Query

from app.config import get_settings
from app.ratelimit import limiter
from app.schemas import SearchMode, SearchResponse
from app.security.deps import SessionDep, SettingsDep, Viewer
from app.services import search as service

router = APIRouter(prefix="/v1/search", tags=["search"])


def query_embedder() -> Embedder:
    settings = get_settings()
    return get_embedder(settings.embedding_backend, settings.embedding_model)


@router.get("")
async def search(
    ctx: Viewer,
    session: SessionDep,
    settings: SettingsDep,
    embedder: Annotated[Embedder, Depends(query_embedder)],
    q: Annotated[str, Query(min_length=1, max_length=500)],
    mode: SearchMode = "hybrid",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> SearchResponse:
    limiter.check(f"search:{ctx.user_id}", settings.search_rate_per_minute)
    vector = None
    if mode != "keyword":
        vector = (await asyncio.to_thread(embedder.embed, [q]))[0]
    hits = await service.search(session, ctx.workspace_id, q, mode, vector, limit)
    return SearchResponse(query=q, mode=mode, hits=hits)
