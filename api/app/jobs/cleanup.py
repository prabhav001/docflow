"""Delete uploads that were started but never confirmed: python -m app.jobs.cleanup

Run nightly (Kubernetes CronJob).
"""

import asyncio

import structlog
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.db import SessionLocal, engine
from app.models import Document, RefreshToken
from app.observability import configure_logging
from app.storage import Storage, get_storage

log = structlog.get_logger()


async def cleanup(sessions: async_sessionmaker[AsyncSession], storage: Storage) -> int:
    async with sessions() as session:
        stale = list(
            await session.scalars(
                select(Document)
                .where(
                    Document.status == "PENDING_UPLOAD",
                    Document.updated_at < func.now() - text("interval '24 hours'"),
                )
                .with_for_update(skip_locked=True)
            )
        )
        keys = [d.s3_key for d in stale]
        for document in stale:
            await session.delete(document)
        await session.execute(delete(RefreshToken).where(RefreshToken.expires_at < func.now()))
        await session.commit()
    for key in keys:
        await storage.delete(key)
    return len(keys)


async def _main() -> None:
    removed = await cleanup(SessionLocal, get_storage())
    log.info("cleanup.done", removed=removed)
    await engine.dispose()


if __name__ == "__main__":
    configure_logging(get_settings().log_level)
    asyncio.run(_main())
