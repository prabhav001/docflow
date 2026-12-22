import os
import socket
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    log_level: str = "INFO"
    worker_id: str = Field(default_factory=lambda: f"{socket.gethostname()}-{os.getpid()}")

    database_url: str = "postgresql+asyncpg://docflow:docflow@localhost:5432/docflow"

    aws_region: str = "ap-south-1"
    sqs_endpoint_url: str | None = None  # ElasticMQ locally, empty on AWS
    queue_url: str = "http://localhost:9324/000000000000/docflow-jobs"
    s3_endpoint_url: str | None = None
    s3_bucket: str = "docflow-local"

    # One message at a time: documents are slow, and prefetched messages would burn
    # receive counts while waiting (and starve other replicas).
    max_messages: int = 1
    wait_time_seconds: int = 20
    lease_seconds: int = 300  # also used as the SQS visibility timeout
    heartbeat_seconds: float = 60
    max_attempts: int = 5  # must match the queue's maxReceiveCount
    retry_backoff_seconds: int = 30
    document_timeout_seconds: int = 900

    max_upload_mb: int = 50
    max_pages: int = 500
    ocr_dpi: int = 300
    ocr_language: str = "eng"
    ocr_min_chars: int = 50  # pages with less extracted text than this are OCR'd
    chunk_words: int = 400
    chunk_overlap_words: int = 50

    embedding_backend: str = "fastembed"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    metrics_port: int = 9100


@lru_cache
def get_settings() -> WorkerSettings:
    return WorkerSettings()
