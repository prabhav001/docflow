"""Transactional outbox relay: python -m app.outbox.relay

Phase 4 (see the build guide) implements the loop:
    SELECT ... FROM outbox WHERE published_at IS NULL ORDER BY id LIMIT 100 FOR UPDATE SKIP LOCKED
    -> SQS SendMessageBatch -> UPDATE outbox SET published_at = now() -> COMMIT

Until then this process only starts, logs and shuts down cleanly, so Compose and
Kubernetes manifests can already include it.
"""

import asyncio
import signal

import structlog

from app.config import get_settings
from app.observability import configure_logging

log = structlog.get_logger()
POLL_INTERVAL_SECONDS = 1.0


async def run(stop: asyncio.Event) -> None:
    log.info("relay.started")
    while not stop.is_set():
        # Phase 4: publish_batch() goes here.
        try:
            await asyncio.wait_for(stop.wait(), timeout=POLL_INTERVAL_SECONDS)
        except TimeoutError:
            continue
    log.info("relay.stopped")


def main() -> None:
    configure_logging(get_settings().log_level)
    stop = asyncio.Event()

    async def _main() -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, stop.set)
        await run(stop)

    asyncio.run(_main())


if __name__ == "__main__":
    main()
