import asyncio

from sqlalchemy import func, select, text

from app.db import SessionLocal
from app.jobs.cleanup import cleanup
from app.models import Outbox
from app.storage import get_storage
from tests.integration.conftest import PDF, send_to_storage


async def outbox_count() -> int:
    async with SessionLocal() as session:
        return int(await session.scalar(select(func.count()).select_from(Outbox)) or 0)


async def test_upload_complete_queues_exactly_one_job(alice):
    document_id = await alice.upload()
    again = await alice.client.post(f"/v1/uploads/{document_id}/complete")
    assert again.status_code == 202
    assert again.json()["status"] == "QUEUED"
    assert await outbox_count() == 1


async def test_complete_before_the_file_arrives_is_refused(alice):
    document_id = (await alice.create_upload()).json()["document"]["id"]
    response = await alice.client.post(f"/v1/uploads/{document_id}/complete")
    assert response.status_code == 409
    assert await outbox_count() == 0


async def test_uploaded_size_must_match(alice):
    body = (await alice.create_upload(size_bytes=len(PDF) + 5)).json()
    await send_to_storage(body["upload"], PDF)
    response = await alice.client.post(f"/v1/uploads/{body['document']['id']}/complete")
    assert response.status_code == 409
    assert response.json()["type"].endswith("size_mismatch")


async def test_same_file_is_deduplicated_per_workspace(alice, bob):
    document_id = await alice.upload()
    again = await alice.create_upload()
    assert again.status_code == 200
    assert again.json()["document"]["id"] == document_id
    assert again.json()["upload"] is None
    other = await bob.create_upload()
    assert other.status_code == 201


async def test_concurrent_identical_uploads_create_one_document(alice):
    responses = await asyncio.gather(*(alice.create_upload() for _ in range(5)))
    assert sorted(r.status_code for r in responses) == [200, 200, 200, 200, 201]
    assert len({r.json()["document"]["id"] for r in responses}) == 1


async def test_idempotency_key(alice):
    alice.client.headers["Idempotency-Key"] = "key-1"
    first = await alice.create_upload()
    replay = await alice.create_upload()
    assert first.json()["document"]["id"] == replay.json()["document"]["id"]
    different = await alice.create_upload(PDF + b"other")
    assert different.status_code == 422


async def test_limits(alice):
    too_big = await alice.create_upload(size_bytes=51 * 1024 * 1024)
    assert too_big.status_code == 413
    wrong_type = await alice.create_upload(content_type="text/html")
    assert wrong_type.status_code == 422
    async with SessionLocal() as session, session.begin():
        await session.execute(text("UPDATE workspaces SET quota_bytes = 10"))
    over_quota = await alice.create_upload()
    assert over_quota.status_code == 413
    assert over_quota.json()["type"].endswith("quota_exceeded")


async def test_pagination(alice):
    for i in range(5):
        await alice.create_upload(PDF + str(i).encode())
    seen: list[str] = []
    cursor = None
    while True:
        params = {"limit": 2} | ({"cursor": cursor} if cursor else {})
        page = (await alice.client.get("/v1/documents", params=params)).json()
        seen += [d["id"] for d in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert len(seen) == len(set(seen)) == 5
    assert (await alice.client.get("/v1/documents?cursor=junk")).status_code == 422


async def test_delete_removes_document_and_object(alice):
    document_id = await alice.upload()
    assert (await alice.client.delete(f"/v1/documents/{document_id}")).status_code == 204
    assert (await alice.client.get(f"/v1/documents/{document_id}")).status_code == 404
    key = f"ws/{alice.workspace_id}/docs/{document_id}/original"
    assert await get_storage().object_size(key) is None


async def test_failed_document_can_be_retried(alice):
    document_id = await alice.upload()
    assert (await alice.client.post(f"/v1/documents/{document_id}/retry")).status_code == 409
    async with SessionLocal() as session, session.begin():
        await session.execute(
            text("UPDATE documents SET status = 'FAILED', error_code = 'x', attempts = 5")
        )
    response = await alice.client.post(f"/v1/documents/{document_id}/retry")
    assert response.status_code == 202
    assert response.json()["attempts"] == 0
    assert await outbox_count() == 2


async def test_cleanup_removes_only_abandoned_uploads(alice):
    await alice.create_upload(PDF + b"abandoned")
    kept = await alice.upload()
    async with SessionLocal() as session, session.begin():
        await session.execute(text("UPDATE documents SET updated_at = now() - interval '2 days'"))
    assert await cleanup(SessionLocal, get_storage()) == 1
    items = (await alice.client.get("/v1/documents")).json()["items"]
    assert [d["id"] for d in items] == [kept]
