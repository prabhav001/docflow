"""Worker entrypoint: python -m worker.main

Phase 0 skeleton: long-polls the queue, validates messages against the shared
contract and shuts down gracefully on SIGTERM. Phase 5 replaces ``handle`` with
claim -> extract -> OCR -> chunk -> embed -> store.
"""

import logging
import signal
import threading
from types import FrameType

import structlog
from docflow_contracts import ProcessDocument
from pydantic import ValidationError

from worker.config import get_settings
from worker.queue import JobQueue, QueueMessage

log = structlog.get_logger()
stop_event = threading.Event()


def _request_stop(signum: int, _frame: FrameType | None) -> None:
    log.info("worker.stop_requested", signal=signum)
    stop_event.set()


def handle(message: QueueMessage, queue: JobQueue) -> None:
    try:
        job = ProcessDocument.model_validate_json(message.body)
    except ValidationError:
        # A malformed message will never succeed: log it and let the DLQ take it
        # after maxReceiveCount instead of deleting evidence.
        log.error("worker.invalid_message", receive_count=message.receive_count)
        return

    structlog.contextvars.bind_contextvars(document_id=str(job.document_id))
    log.info("worker.job_received", receive_count=message.receive_count)
    # Phase 5: claim with a lease, run the pipeline, then delete on success or permanent failure.
    queue.delete(message)
    structlog.contextvars.unbind_contextvars("document_id")


def main() -> None:
    settings = get_settings()
    logging.basicConfig(format="%(message)s", level=settings.log_level)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ]
    )
    structlog.contextvars.bind_contextvars(worker_id=settings.worker_id)

    signal.signal(signal.SIGTERM, _request_stop)
    signal.signal(signal.SIGINT, _request_stop)

    queue = JobQueue(settings)
    log.info("worker.started")
    while not stop_event.is_set():
        for message in queue.receive():
            if stop_event.is_set():
                break  # unprocessed messages become visible again after the timeout
            handle(message, queue)
    log.info("worker.stopped")


if __name__ == "__main__":
    main()
