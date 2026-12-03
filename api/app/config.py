from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables (12-factor)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "docflow-api"
    environment: str = "local"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://docflow:docflow@localhost:5432/docflow"
    db_pool_size: int = 10

    s3_endpoint_url: str | None = None  # empty on AWS, MinIO URL locally
    s3_bucket: str = "docflow-local"
    aws_region: str = "ap-south-1"
    queue_url: str = "http://localhost:9324/000000000000/docflow-jobs"

    jwt_secret: str = Field(default="change-me-in-.env", min_length=16)
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    max_upload_mb: int = 50
    max_pages: int = 500
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
