from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    log_level: str = "INFO"
    worker_id: str = "worker-local"  # set to the pod name in Kubernetes

    aws_region: str = "ap-south-1"
    sqs_endpoint_url: str | None = None  # ElasticMQ locally, empty on AWS
    queue_url: str = "http://localhost:9324/000000000000/docflow-jobs"
    visibility_timeout_seconds: int = 300
    wait_time_seconds: int = 20
    max_messages: int = 10

    s3_endpoint_url: str | None = None
    s3_bucket: str = "docflow-local"

    chunk_words: int = 400
    chunk_overlap_words: int = 50


@lru_cache
def get_settings() -> WorkerSettings:
    return WorkerSettings()
