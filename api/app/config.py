from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "change-me-in-.env-before-deploying-docflow"  # noqa: S105


class Settings(BaseSettings):
    """All configuration comes from environment variables (12-factor)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    app_name: str = "docflow-api"
    environment: str = "local"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://docflow:docflow@localhost:5432/docflow"
    db_pool_size: int = 10

    aws_region: str = "ap-south-1"
    s3_endpoint_url: str | None = None  # empty on AWS, SeaweedFS URL locally
    # Host the *browser* uses for pre-signed uploads, when it differs from ours (Compose).
    s3_public_endpoint_url: str | None = None
    s3_bucket: str = "docflow-local"
    sqs_endpoint_url: str | None = None
    queue_url: str = "http://localhost:9324/000000000000/docflow-jobs"
    dlq_url: str | None = None

    jwt_secret: str = Field(default=DEV_JWT_SECRET, min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = True

    max_upload_mb: int = 50
    max_attempts: int = 5  # must match the queue's maxReceiveCount
    default_quota_mb: int = 2048
    upload_url_expiry_seconds: int = 600

    auth_rate_per_minute: int = 20
    search_rate_per_minute: int = 6000

    embedding_backend: str = "fastembed"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    relay_poll_seconds: float = 0.5
    metrics_port: int = 9100

    cors_origins: list[str] = ["http://localhost:5173"]

    @model_validator(mode="after")
    def _refuse_dev_secret_outside_local(self) -> "Settings":
        if self.environment not in ("local", "test") and self.jwt_secret == DEV_JWT_SECRET:
            raise ValueError("JWT_SECRET must be set when ENVIRONMENT is not local or test")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
