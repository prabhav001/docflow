import hashlib
import os
import subprocess
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import boto3
import pytest
from docflow_contracts import ProcessDocument
from docflow_contracts.embedding import HashEmbedder
from moto.server import ThreadedMotoServer
from sqlalchemy import Engine, text

from tests.conftest import MOTO_PORT, MOTO_URL
from worker.claim import make_engine
from worker.config import WorkerSettings
from worker.processor import Processor
from worker.queue import JobQueue, QueueMessage
from worker.storage import ObjectStore

DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
if not DATABASE_URL:
    pytest.skip("set TEST_DATABASE_URL to run integration tests", allow_module_level=True)

BUCKET = "docflow-test"


def aws(service: str):  # type: ignore[no-untyped-def]
    return boto3.client(service, endpoint_url=MOTO_URL, region_name="ap-south-1")


@pytest.fixture(scope="session", autouse=True)
def schema() -> None:
    api = Path(__file__).resolve().parents[3] / "api"
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    subprocess.run(  # noqa: S603
        ["uv", "run", "--frozen", "alembic", "upgrade", "head"],  # noqa: S607
        cwd=api,
        env=env | {"DATABASE_URL": DATABASE_URL},
        check=True,
    )


@pytest.fixture(scope="session", autouse=True)
def moto() -> Iterator[None]:
    server = ThreadedMotoServer(port=MOTO_PORT, verbose=False)
    server.start()
    aws("s3").create_bucket(
        Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
    )
    yield
    server.stop()


@dataclass
class Harness:
    settings: WorkerSettings
    engine: Engine
    queue: JobQueue
    processor: Processor
    workspace_id: uuid.UUID
    user_id: uuid.UUID
    dlq_url: str

    def add_document(
        self, data: bytes, content_type: str = "application/pdf", sha256: str | None = None
    ) -> uuid.UUID:
        document_id = uuid.uuid4()
        key = f"ws/{self.workspace_id}/docs/{document_id}/original"
        aws("s3").put_object(Bucket=BUCKET, Key=key, Body=data)
        self.execute(
            "INSERT INTO documents (id, workspace_id, uploaded_by, filename, content_type, "
            "size_bytes, sha256, s3_key, status) VALUES (:id, :ws, :user, 'f', :type, :size, "
            ":sha, :key, 'QUEUED')",
            id=document_id,
            ws=self.workspace_id,
            user=self.user_id,
            type=content_type,
            size=len(data),
            sha=sha256 or hashlib.sha256(data).hexdigest(),
            key=key,
        )
        return document_id

    def send(self, document_id: uuid.UUID, times: int = 1) -> None:
        body = ProcessDocument(
            message_id=uuid.uuid4(), document_id=document_id, workspace_id=self.workspace_id
        ).model_dump_json()
        for _ in range(times):
            aws("sqs").send_message(QueueUrl=self.settings.queue_url, MessageBody=body)

    def receive(self) -> QueueMessage:
        [message] = self.queue.receive()
        return message

    def execute(self, sql: str, **params: object) -> None:
        with self.engine.begin() as conn:
            conn.execute(text(sql), params)

    def document(self, document_id: uuid.UUID):  # type: ignore[no-untyped-def]
        with self.engine.connect() as conn:
            return conn.execute(
                text("SELECT * FROM documents WHERE id = :id"), {"id": document_id}
            ).one()

    def scalar(self, sql: str, **params: object) -> object:
        with self.engine.connect() as conn:
            return conn.execute(text(sql), params).scalar_one()

    def queue_size(self, url: str | None = None) -> int:
        attributes = aws("sqs").get_queue_attributes(
            QueueUrl=url or self.settings.queue_url,
            AttributeNames=["ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible"],
        )["Attributes"]
        return sum(int(v) for v in attributes.values())


@pytest.fixture
def harness() -> Iterator[Harness]:
    sqs = aws("sqs")
    name = uuid.uuid4().hex
    dlq_url = sqs.create_queue(QueueName=f"dlq-{name}")["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]
    queue_url = sqs.create_queue(
        QueueName=f"jobs-{name}",
        Attributes={
            "RedrivePolicy": f'{{"deadLetterTargetArn":"{dlq_arn}","maxReceiveCount":"3"}}'
        },
    )["QueueUrl"]
    settings = WorkerSettings(
        database_url=DATABASE_URL,
        sqs_endpoint_url=MOTO_URL,
        s3_endpoint_url=MOTO_URL,
        s3_bucket=BUCKET,
        queue_url=queue_url,
        wait_time_seconds=1,
        max_attempts=3,
        retry_backoff_seconds=0,
        ocr_dpi=200,
        ocr_min_chars=20,
        max_pages=10,
        _env_file=None,
    )
    engine = make_engine(DATABASE_URL)
    queue = JobQueue(settings)
    processor = Processor(settings, engine, ObjectStore(settings), queue, HashEmbedder())
    user_id, workspace_id = uuid.uuid4(), uuid.uuid4()
    harness = Harness(settings, engine, queue, processor, workspace_id, user_id, dlq_url)
    harness.execute("TRUNCATE users, workspaces CASCADE")
    harness.execute(
        "INSERT INTO users (id, email, password_hash) VALUES (:id, 'w@example.com', 'x')",
        id=user_id,
    )
    harness.execute(
        "INSERT INTO workspaces (id, name, owner_id, quota_bytes) VALUES (:id, 'w', :u, 1000000)",
        id=workspace_id,
        u=user_id,
    )
    yield harness
    engine.dispose()
