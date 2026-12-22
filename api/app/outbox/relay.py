"""Transactional outbox relay: python -m app.outbox.relay

Publishes committed outbox rows to SQS. ``FOR UPDATE SKIP LOCKED`` makes several
relays safe; a crash between send and commit re-sends, and workers are
idempotent, so delivery is at-least-once (ADR-0002).

It also does the periodic housekeeping: queue gauges, purging old rows and
failing documents whose worker died on every attempt.
"""

import asyncio
import json
import signal
import time
from typing import TYPE_CHECKING, Any

import boto3
import structlog
from docflow_contracts.tracing import configure_tracing, context_from_traceparent
from opentelemetry import trace
from prometheus_client import Counter, Gauge, start_http_server
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings, get_settings
from app.db import SessionLocal
from app.models import Outbox
from app.observability import configure_logging

if TYPE_CHECKING:
    from mypy_boto3_sqs.client import SQSClient

log = structlog.get_logger()
tracer = trace.get_tracer("docflow.relay")

BATCH = 100
SQS_BATCH = 10
HOUSEKEEPING_SECONDS = 15

PUBLISHED = Counter("outbox_published_total", "Outbox rows sent to the queue")
UNPUBLISHED = Gauge("outbox_unpublished_rows", "Rows waiting to be published")
LAG = Gauge("outbox_lag_seconds", "Age of the oldest unpublished row")
QUEUE_VISIBLE = Gauge("queue_visible_messages", "Messages waiting in the main queue")
DLQ_MESSAGES = Gauge("dlq_messages", "Messages in the dead-letter queue")


def sqs_client(settings: Settings) -> "SQSClient":
    return boto3.client(
        "sqs", region_name=settings.aws_region, endpoint_url=settings.sqs_endpoint_url
    )


async def publish_batch(
    sessions: async_sessionmaker[AsyncSession], sqs: "SQSClient", queue_url: str
) -> int:
    """Publish up to BATCH rows and return how many were sent."""
    async with sessions() as session, session.begin():
        rows = list(
            await session.scalars(
                select(Outbox)
                .where(Outbox.published_at.is_(None))
                .order_by(Outbox.id)
                .limit(BATCH)
                .with_for_update(skip_locked=True)
            )
        )
        sent: list[int] = []
        for start in range(0, len(rows), SQS_BATCH):
            batch = rows[start : start + SQS_BATCH]
            entries: list[Any] = [
                {"Id": str(row.id), "MessageBody": json.dumps(row.payload)} for row in batch
            ]
            parent = context_from_traceparent(batch[0].payload.get("trace_parent"))
            try:
                with tracer.start_as_current_span("outbox.publish", context=parent):
                    response = await asyncio.to_thread(
                        sqs.send_message_batch, QueueUrl=queue_url, Entries=entries
                    )
            except Exception:
                log.exception("relay.send_failed", unsent=len(rows) - start)
                break  # commit what was already sent; the rest stays unpublished
            sent.extend(int(ok["Id"]) for ok in response.get("Successful", []))
            for failure in response.get("Failed", []):
                log.error("relay.entry_failed", outbox_id=failure["Id"], code=failure["Code"])
        if sent:
            await session.execute(
                update(Outbox).where(Outbox.id.in_(sent)).values(published_at=func.now())
            )
    PUBLISHED.inc(len(sent))
    return len(sent)


async def housekeeping(sessions: async_sessionmaker[AsyncSession], max_attempts: int) -> None:
    async with sessions() as session, session.begin():
        count, lag = (
            await session.execute(
                select(
                    func.count(),
                    func.coalesce(
                        func.extract("epoch", func.now() - func.min(Outbox.created_at)), 0
                    ),
                ).where(Outbox.published_at.is_(None))
            )
        ).one()
        UNPUBLISHED.set(count)
        LAG.set(float(lag))
        await session.execute(
            delete(Outbox).where(Outbox.published_at < func.now() - text("interval '7 days'"))
        )
        # A worker that crashes the process every time never gets to mark the document.
        await session.execute(
            text(
                "UPDATE documents SET status = 'FAILED', error_code = 'retries_exhausted', "
                "lease_owner = NULL, lease_expires_at = NULL, updated_at = now() "
                "WHERE status = 'PROCESSING' AND attempts >= :max "
                "AND lease_expires_at < now() - interval '5 minutes'"
            ),
            {"max": max_attempts},
        )


async def queue_gauges(sqs: "SQSClient", settings: Settings) -> None:
    for url, gauge in ((settings.queue_url, QUEUE_VISIBLE), (settings.dlq_url, DLQ_MESSAGES)):
        if not url:
            continue
        response = await asyncio.to_thread(
            sqs.get_queue_attributes,
            QueueUrl=url,
            AttributeNames=["ApproximateNumberOfMessages"],
        )
        gauge.set(int(response["Attributes"]["ApproximateNumberOfMessages"]))


async def run(stop: asyncio.Event, settings: Settings) -> None:
    sqs = sqs_client(settings)
    next_housekeeping = 0.0
    log.info("relay.started")
    while not stop.is_set():
        sent = 0
        try:
            sent = await publish_batch(SessionLocal, sqs, settings.queue_url)
            if time.monotonic() >= next_housekeeping:
                next_housekeeping = time.monotonic() + HOUSEKEEPING_SECONDS
                await housekeeping(SessionLocal, settings.max_attempts)
                await queue_gauges(sqs, settings)
        except Exception:
            log.exception("relay.iteration_failed")
        if sent == BATCH:
            continue  # backlog: keep going
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.relay_poll_seconds)
        except TimeoutError:
            continue
    log.info("relay.stopped")


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    configure_tracing("docflow-relay")
    start_http_server(settings.metrics_port)

    async def _main() -> None:
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, stop.set)
        await run(stop, settings)

    asyncio.run(_main())


if __name__ == "__main__":
    main()
