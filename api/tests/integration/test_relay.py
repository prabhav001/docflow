import asyncio

import boto3
from docflow_contracts import ProcessDocument
from sqlalchemy import func, select, text

from app.db import SessionLocal
from app.models import Outbox
from app.outbox.relay import housekeeping, publish_batch
from tests.conftest import MOTO_URL


def sqs():
    return boto3.client("sqs", endpoint_url=MOTO_URL, region_name="ap-south-1")


def drain(queue_url: str) -> list[ProcessDocument]:
    messages: list[ProcessDocument] = []
    client = sqs()
    while batch := client.receive_message(
        QueueUrl=queue_url, MaxNumberOfMessages=10, VisibilityTimeout=60
    ).get("Messages"):
        messages += [ProcessDocument.model_validate_json(m["Body"]) for m in batch]
    return messages


async def unpublished() -> int:
    async with SessionLocal() as session:
        query = select(func.count()).select_from(Outbox).where(Outbox.published_at.is_(None))
        return int(await session.scalar(query) or 0)


async def test_publishes_once_and_marks_rows(alice, queue_url):
    document_id = await alice.upload()
    assert await publish_batch(SessionLocal, sqs(), queue_url) == 1
    assert await publish_batch(SessionLocal, sqs(), queue_url) == 0
    [message] = drain(queue_url)
    assert str(message.document_id) == document_id
    assert str(message.workspace_id) == alice.workspace_id


async def test_job_survives_a_queue_outage(alice, queue_url):
    """The API committed but the job could not be sent: it must go out later."""
    await alice.upload()
    broken = boto3.client("sqs", endpoint_url="http://127.0.0.1:1", region_name="ap-south-1")
    assert await publish_batch(SessionLocal, broken, queue_url) == 0
    assert await unpublished() == 1
    assert await publish_batch(SessionLocal, sqs(), queue_url) == 1
    assert len(drain(queue_url)) == 1


async def test_two_relays_do_not_send_the_same_row_twice(alice, queue_url):
    for i in range(25):
        await alice.upload(b"%PDF-1.4 " + str(i).encode())
    sent = await asyncio.gather(
        publish_batch(SessionLocal, sqs(), queue_url),
        publish_batch(SessionLocal, sqs(), queue_url),
    )
    assert sum(sent) == 25
    assert len({m.document_id for m in drain(queue_url)}) == 25


async def test_housekeeping_fails_documents_whose_worker_always_dies(alice):
    await alice.upload()
    async with SessionLocal() as session, session.begin():
        await session.execute(
            text(
                "UPDATE documents SET status = 'PROCESSING', attempts = 5, lease_owner = 'dead', "
                "lease_expires_at = now() - interval '10 minutes'"
            )
        )
    await housekeeping(SessionLocal, max_attempts=5)
    [document] = (await alice.client.get("/v1/documents")).json()["items"]
    assert (document["status"], document["error_code"]) == ("FAILED", "retries_exhausted")
