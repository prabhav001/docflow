import os
import subprocess
import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass

import boto3
import httpx
import pytest
from moto.server import ThreadedMotoServer
from sqlalchemy import text

from tests.conftest import MOTO_PORT, MOTO_URL

if not os.environ.get("TEST_DATABASE_URL"):
    pytest.skip("set TEST_DATABASE_URL to run integration tests", allow_module_level=True)

PDF = b"%PDF-1.4 test file "


@pytest.fixture(scope="session", autouse=True)
def schema() -> None:
    subprocess.run(["alembic", "upgrade", "head"], check=True)  # noqa: S607


@pytest.fixture(scope="session", autouse=True)
def aws() -> Iterator[None]:
    server = ThreadedMotoServer(port=MOTO_PORT, verbose=False)
    server.start()
    boto3.client("s3", endpoint_url=MOTO_URL, region_name="ap-south-1").create_bucket(
        Bucket="docflow-test",
        CreateBucketConfiguration={"LocationConstraint": "ap-south-1"},
    )
    yield
    server.stop()


@pytest.fixture
def queue_url() -> str:
    """A fresh queue per test, so messages never leak between tests."""
    sqs = boto3.client("sqs", endpoint_url=MOTO_URL, region_name="ap-south-1")
    return sqs.create_queue(QueueName=f"jobs-{uuid.uuid4().hex}")["QueueUrl"]


@pytest.fixture(autouse=True)
async def clean_database() -> None:
    from app.db import engine

    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE users, workspaces, memberships, documents, chunks, outbox, "
                "refresh_tokens, idempotency_keys, processing_attempts CASCADE"
            )
        )


def new_client() -> httpx.AsyncClient:
    from app.main import create_app

    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="http://test"
    )


@dataclass
class Account:
    client: httpx.AsyncClient
    email: str
    workspace_id: str

    async def create_upload(self, content: bytes = PDF, **overrides: object) -> httpx.Response:
        import hashlib

        body = {
            "filename": "report.pdf",
            "size_bytes": len(content),
            "content_type": "application/pdf",
            "sha256": hashlib.sha256(content).hexdigest(),
        } | overrides
        return await self.client.post("/v1/uploads", json=body)

    async def upload(self, content: bytes = PDF) -> str:
        """Create, send to object storage and confirm. Returns the document id."""
        response = await self.create_upload(content)
        assert response.status_code == 201, response.text
        body = response.json()
        await send_to_storage(body["upload"], content)
        done = await self.client.post(f"/v1/uploads/{body['document']['id']}/complete")
        assert done.status_code == 202, done.text
        return str(body["document"]["id"])


async def send_to_storage(target: dict[str, object], content: bytes) -> None:
    async with httpx.AsyncClient() as http:
        response = await http.post(
            str(target["url"]),
            data=target["fields"],  # type: ignore[arg-type]
            files={"file": ("f", content)},
        )
    assert response.status_code in (200, 204), response.text


@pytest.fixture
async def make_account() -> AsyncIterator[object]:
    clients: list[httpx.AsyncClient] = []

    async def make(email: str) -> Account:
        client = new_client()
        clients.append(client)
        response = await client.post(
            "/v1/auth/register", json={"email": email, "password": "correct-horse"}
        )
        assert response.status_code == 201, response.text
        client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        me = (await client.get("/v1/auth/me")).json()
        return Account(client, email, me["workspaces"][0]["id"])

    yield make
    for client in clients:
        await client.aclose()


@pytest.fixture
async def alice(make_account) -> Account:  # type: ignore[no-untyped-def]
    return await make_account("alice@example.com")


@pytest.fixture
async def bob(make_account) -> Account:  # type: ignore[no-untyped-def]
    return await make_account("bob@example.com")
