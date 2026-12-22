"""One message in, one decision out: delete it, leave it, or let it retry."""

import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import structlog
from docflow_contracts import ProcessDocument
from docflow_contracts.embedding import Embedder
from docflow_contracts.tracing import context_from_traceparent
from opentelemetry import trace
from prometheus_client import Counter, Histogram
from pydantic import ValidationError
from sqlalchemy import Engine

from worker import claim as claims
from worker.config import WorkerSettings
from worker.pipeline.chunk import chunk_pages
from worker.pipeline.errors import LeaseLost, PermanentError
from worker.pipeline.extract import extract_image, extract_pdf, verify_file
from worker.pipeline.store import store
from worker.queue import JobQueue, QueueMessage
from worker.storage import ObjectStore

log = structlog.get_logger()
tracer = trace.get_tracer("docflow.worker")

PROCESSED = Counter("documents_processed_total", "Messages handled", ["outcome"])
STEP_SECONDS = Histogram(
    "processing_duration_seconds",
    "Time per pipeline step",
    ["step"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120, 300, 900),
)


@contextmanager
def _step(name: str) -> Iterator[None]:
    with tracer.start_as_current_span(name), STEP_SECONDS.labels(name).time():
        yield


class Processor:
    def __init__(
        self,
        settings: WorkerSettings,
        engine: Engine,
        storage: ObjectStore,
        queue: JobQueue,
        embedder: Embedder,
    ) -> None:
        self.settings = settings
        self.engine = engine
        self.storage = storage
        self.queue = queue
        self.embedder = embedder

    def handle(self, message: QueueMessage) -> str:
        """Process one delivery and return the outcome label."""
        structlog.contextvars.unbind_contextvars("document_id", "workspace_id")
        try:
            job = ProcessDocument.model_validate_json(message.body)
        except ValidationError:
            # Never succeeds: keep the evidence and let the queue move it to the DLQ.
            log.error("worker.invalid_message", receive_count=message.receive_count)
            return self._record("invalid")

        structlog.contextvars.bind_contextvars(
            document_id=str(job.document_id), workspace_id=str(job.workspace_id)
        )
        parent = context_from_traceparent(job.trace_parent)
        with tracer.start_as_current_span("document.process", context=parent):
            return self._record(self._claim_and_run(job, message))

    @staticmethod
    def _record(outcome: str) -> str:
        PROCESSED.labels(outcome).inc()
        log.info("worker.handled", outcome=outcome)
        return outcome

    def _claim_and_run(self, job: ProcessDocument, message: QueueMessage) -> str:
        claimed = claims.claim(
            self.engine, job.document_id, self.settings.worker_id, self.settings.lease_seconds
        )
        if isinstance(claimed, claims.Unclaimed):
            if claimed is claims.Unclaimed.BUSY:
                return "busy"  # leave it: it reappears if the other worker dies
            self.queue.delete(message)
            return "duplicate"

        try:
            with self._heartbeat(claimed, message):
                self._run(claimed)
        except PermanentError as exc:
            claims.fail(self.engine, claimed, exc.code, str(exc.__cause__ or exc))
            self.queue.delete(message)
            return "failed"
        except LeaseLost:
            log.warning("worker.lease_lost")
            return "lease_lost"
        except Exception as exc:
            log.exception("worker.transient_error", receive_count=message.receive_count)
            return self._retry_later(claimed, message, exc)
        self.queue.delete(message)
        return "ready"

    def _retry_later(self, job: claims.Claim, message: QueueMessage, exc: Exception) -> str:
        detail = f"{type(exc).__name__}: {exc}"
        if message.receive_count >= self.settings.max_attempts:
            # Out of retries: tell the user, but keep the message so it lands in the DLQ.
            claims.fail(self.engine, job, "retries_exhausted", detail)
            self.queue.set_visibility(message, 0)
            return "exhausted"
        claims.release(self.engine, job, detail)
        backoff = self.settings.retry_backoff_seconds * message.receive_count
        self.queue.set_visibility(message, min(backoff, self.settings.lease_seconds))
        return "retry"

    def _run(self, job: claims.Claim) -> None:
        cfg = self.settings
        deadline = time.monotonic() + cfg.document_timeout_seconds
        with tempfile.TemporaryDirectory(prefix="docflow-") as directory:
            path = Path(directory) / "original"
            with _step("download"):
                self.storage.download(job.s3_key, path)
                verify_file(path, job.content_type, job.sha256)
            with _step("extract"):
                if job.content_type == "application/pdf":
                    pages = extract_pdf(
                        path,
                        cfg.max_pages,
                        cfg.ocr_dpi,
                        cfg.ocr_language,
                        cfg.ocr_min_chars,
                        deadline,
                    )
                else:
                    pages = extract_image(path, cfg.ocr_language)
        with _step("chunk"):
            chunks = chunk_pages(pages, cfg.chunk_words, cfg.chunk_overlap_words)
        with _step("embed"):
            vectors: list[list[float]] = []
            for start in range(0, len(chunks), 32):
                if time.monotonic() > deadline:
                    raise PermanentError("processing_timeout")
                vectors.extend(self.embedder.embed([c.text for c in chunks[start : start + 32]]))
        with _step("store"):
            store(self.engine, job, chunks, vectors, len(pages))

    @contextmanager
    def _heartbeat(self, job: claims.Claim, message: QueueMessage) -> Iterator[None]:
        """Keep both the database lease and the queue message ours while we work."""
        done = threading.Event()

        def beat() -> None:
            while not done.wait(self.settings.heartbeat_seconds):
                try:
                    if not claims.extend(self.engine, job, self.settings.lease_seconds):
                        return
                    self.queue.set_visibility(message, self.settings.lease_seconds)
                except Exception:
                    log.exception("worker.heartbeat_failed")

        thread = threading.Thread(target=beat, name="heartbeat", daemon=True)
        thread.start()
        try:
            yield
        finally:
            done.set()
            thread.join(timeout=5)
