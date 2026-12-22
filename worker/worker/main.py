"""Worker entrypoint: python -m worker.main

Long-polls the queue and hands each message to the Processor. On SIGTERM it
finishes the current document and exits; if it is killed first, the lease and
visibility timeout expire and another worker takes over.
"""

import logging
import signal
import threading
from types import FrameType

import structlog
from docflow_contracts.embedding import get_embedder
from docflow_contracts.tracing import configure_tracing
from opentelemetry import trace
from opentelemetry.instrumentation.botocore import BotocoreInstrumentor
from prometheus_client import start_http_server
from structlog.typing import EventDict

from worker.claim import make_engine
from worker.config import get_settings
from worker.processor import Processor
from worker.queue import JobQueue
from worker.storage import ObjectStore

log = structlog.get_logger()
stop_event = threading.Event()


def _request_stop(signum: int, _frame: FrameType | None) -> None:
    log.info("worker.stop_requested", signal=signum)
    stop_event.set()


def _add_trace_id(_logger: object, _method: str, event: EventDict) -> EventDict:
    context = trace.get_current_span().get_span_context()
    if context.is_valid:
        event["trace_id"] = format(context.trace_id, "032x")
    return event


def configure_logging(level: str) -> None:
    logging.basicConfig(format="%(message)s", level=level)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            _add_trace_id,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
    )


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    structlog.contextvars.bind_contextvars(worker_id=settings.worker_id)
    if configure_tracing("docflow-worker"):
        BotocoreInstrumentor().instrument()  # type: ignore[no-untyped-call]

    signal.signal(signal.SIGTERM, _request_stop)
    signal.signal(signal.SIGINT, _request_stop)

    queue = JobQueue(settings)
    processor = Processor(
        settings,
        make_engine(settings.database_url),
        ObjectStore(settings),
        queue,
        get_embedder(settings.embedding_backend, settings.embedding_model),
    )
    start_http_server(settings.metrics_port)
    log.info("worker.started")
    while not stop_event.is_set():
        try:
            for message in queue.receive():
                processor.handle(message)
        except Exception:
            log.exception("worker.loop_error")
            stop_event.wait(5)  # queue or database down: back off, then try again
    log.info("worker.stopped")


if __name__ == "__main__":
    main()
