"""Test environment. Must run before anything imports ``app``.

Integration tests need a real PostgreSQL with pgvector, given by TEST_DATABASE_URL.
S3 and SQS are served by an in-process moto server.
"""

import os
import socket


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


MOTO_PORT = _free_port()
MOTO_URL = f"http://127.0.0.1:{MOTO_PORT}"

os.environ.update(
    ENVIRONMENT="test",
    LOG_LEVEL="WARNING",
    EMBEDDING_BACKEND="hash",
    JWT_SECRET="test-secret-that-is-long-enough-for-hs256",
    COOKIE_SECURE="false",
    AUTH_RATE_PER_MINUTE="100000",
    AWS_REGION="ap-south-1",
    AWS_ACCESS_KEY_ID="test",
    AWS_SECRET_ACCESS_KEY="test",
    S3_ENDPOINT_URL=MOTO_URL,
    S3_BUCKET="docflow-test",
    SQS_ENDPOINT_URL=MOTO_URL,
)
if database_url := os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = database_url
