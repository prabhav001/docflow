from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.db import ping_database

router = APIRouter(tags=["health"])


def get_db_check() -> Callable[[], Awaitable[bool]]:
    """Dependency so tests can replace the database check."""
    return ping_database


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness: the process is up. Never touches dependencies."""
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(
    response: Response,
    db_check: Annotated[Callable[[], Awaitable[bool]], Depends(get_db_check)],
) -> dict[str, str]:
    """Readiness: only receive traffic when the database is reachable."""
    if not await db_check():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "database": "down"}
    return {"status": "ready", "database": "up"}


@router.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
