"""The reliability guarantees, each proven against a real database and queue."""

import threading
import uuid

import pytest

from tests.files import encrypted_pdf, text_image, text_pdf
from worker import claim as claims
from worker.pipeline.chunk import chunk_pages
from worker.pipeline.errors import LeaseLost
from worker.pipeline.store import store

PAGES = ["The first page talks about annual leave.", "The second page covers travel expenses."]


def chunk_count(harness, document_id) -> int:  # type: ignore[no-untyped-def]
    return harness.scalar("SELECT count(*) FROM chunks WHERE document_id = :d", d=document_id)


def test_pdf_becomes_ready_and_searchable(harness):
    document_id = harness.add_document(text_pdf(PAGES))
    harness.send(document_id)
    assert harness.processor.handle(harness.receive()) == "ready"

    document = harness.document(document_id)
    assert (document.status, document.page_count, document.attempts) == ("READY", 2, 1)
    assert document.lease_owner is None
    assert chunk_count(harness, document_id) == 2
    matches = harness.scalar(
        "SELECT page FROM chunks WHERE tsv @@ websearch_to_tsquery('english', 'travel expense')"
    )
    assert matches == 2
    assert harness.queue_size() == 0
    assert harness.scalar("SELECT outcome FROM processing_attempts") == "ready"


def test_image_goes_through_ocr(harness):
    document_id = harness.add_document(text_image("Warranty certificate"), "image/png")
    harness.send(document_id)
    assert harness.processor.handle(harness.receive()) == "ready"
    assert "arranty" in str(harness.scalar("SELECT text FROM chunks"))


def test_the_same_message_three_times_is_processed_once(harness):
    document_id = harness.add_document(text_pdf(PAGES))
    harness.send(document_id, times=3)
    outcomes = [harness.processor.handle(harness.receive()) for _ in range(3)]
    assert outcomes == ["ready", "duplicate", "duplicate"]
    assert harness.document(document_id).attempts == 1
    assert chunk_count(harness, document_id) == 2
    assert harness.queue_size() == 0


def test_only_one_of_many_concurrent_claims_wins(harness):
    document_id = harness.add_document(text_pdf(PAGES))
    results: list[object] = []
    threads = [
        threading.Thread(
            target=lambda: results.append(claims.claim(harness.engine, document_id, "w", 300))
        )
        for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(isinstance(r, claims.Claim) for r in results) == 1
    assert results.count(claims.Unclaimed.BUSY) == 3


def test_live_lease_leaves_the_message_on_the_queue(harness):
    document_id = harness.add_document(text_pdf(PAGES))
    assert isinstance(claims.claim(harness.engine, document_id, "other", 300), claims.Claim)
    harness.send(document_id)
    assert harness.processor.handle(harness.receive()) == "busy"
    assert harness.queue_size() == 1


def test_another_worker_finishes_after_a_crash(harness):
    document_id = harness.add_document(text_pdf(PAGES))
    # A worker claims the document and is killed before doing anything else.
    claims.claim(harness.engine, document_id, "doomed", 300)
    harness.execute("UPDATE documents SET lease_expires_at = now() - interval '1 second'")
    harness.send(document_id)
    assert harness.processor.handle(harness.receive()) == "ready"
    assert harness.document(document_id).attempts == 2


def test_stale_worker_cannot_overwrite_the_new_owner(harness):
    document_id = harness.add_document(text_pdf(PAGES))
    stale = claims.claim(harness.engine, document_id, "slow", 300)
    harness.execute("UPDATE documents SET lease_expires_at = now() - interval '1 second'")
    fresh = claims.claim(harness.engine, document_id, "fast", 300)
    assert isinstance(stale, claims.Claim) and isinstance(fresh, claims.Claim)

    chunks = chunk_pages(["stale result"])
    with pytest.raises(LeaseLost):
        store(harness.engine, stale, chunks, [[1.0] + [0.0] * 383], 1)
    claims.fail(harness.engine, stale, "x", "stale workers cannot fail it either")
    assert harness.document(document_id).status == "PROCESSING"
    assert chunk_count(harness, document_id) == 0
    assert not claims.extend(harness.engine, stale, 300)
    assert claims.extend(harness.engine, fresh, 300)


@pytest.mark.parametrize(
    ("data", "content_type", "sha256", "code"),
    [
        (b"%PDF-1.7 garbage", "application/pdf", None, "corrupt_file"),
        (encrypted_pdf(), "application/pdf", None, "encrypted_pdf"),
        (text_pdf(["x"] * 11), "application/pdf", None, "too_many_pages"),
        (text_pdf(["x"]), "application/pdf", "0" * 64, "checksum_mismatch"),
        (b"<html></html>", "application/pdf", None, "type_mismatch"),
    ],
)
def test_bad_files_fail_once_and_are_not_retried(harness, data, content_type, sha256, code):
    document_id = harness.add_document(data, content_type, sha256)
    harness.send(document_id)
    assert harness.processor.handle(harness.receive()) == "failed"
    document = harness.document(document_id)
    assert (document.status, document.error_code, document.attempts) == ("FAILED", code, 1)
    assert harness.queue_size() == 0


def test_poison_document_retries_then_lands_in_the_dead_letter_queue(harness, monkeypatch):
    def explode(*_args: object) -> None:
        raise ConnectionError("storage is down")

    monkeypatch.setattr(harness.processor.storage, "download", explode)
    document_id = harness.add_document(text_pdf(PAGES))
    harness.send(document_id)

    assert harness.processor.handle(harness.receive()) == "retry"
    assert harness.document(document_id).status == "QUEUED"
    assert harness.processor.handle(harness.receive()) == "retry"
    assert harness.processor.handle(harness.receive()) == "exhausted"
    document = harness.document(document_id)
    assert (document.status, document.error_code) == ("FAILED", "retries_exhausted")

    assert harness.queue.receive() == []  # redrive happens instead of a 4th delivery
    assert harness.queue_size(harness.dlq_url) == 1


def test_deleted_document_and_invalid_message(harness):
    harness.send(uuid.uuid4())
    assert harness.processor.handle(harness.receive()) == "duplicate"
    harness.processor.queue._client.send_message(
        QueueUrl=harness.settings.queue_url, MessageBody="{}"
    )
    assert harness.processor.handle(harness.receive()) == "invalid"
    assert harness.queue_size() == 1


def test_heartbeat_keeps_a_long_document_leased(harness, monkeypatch):
    document_id = harness.add_document(text_pdf(PAGES))
    harness.send(document_id)
    harness.processor.settings.lease_seconds = 2
    harness.processor.settings.heartbeat_seconds = 0.2
    real_embed = harness.processor.embedder.embed
    seen_busy: list[object] = []

    def slow_embed(texts: list[str]) -> list[list[float]]:
        threading.Event().wait(3)  # longer than the lease
        seen_busy.append(claims.claim(harness.engine, document_id, "thief", 300))
        return real_embed(texts)

    monkeypatch.setattr(harness.processor.embedder, "embed", slow_embed)
    assert harness.processor.handle(harness.receive()) == "ready"
    assert seen_busy == [claims.Unclaimed.BUSY]
