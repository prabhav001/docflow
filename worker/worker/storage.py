"""Thin S3 wrapper."""

from pathlib import Path
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from worker.config import WorkerSettings
from worker.pipeline.errors import PermanentError

if TYPE_CHECKING:
    from mypy_boto3_s3.client import S3Client


class ObjectStore:
    def __init__(self, settings: WorkerSettings) -> None:
        self._bucket = settings.s3_bucket
        self._max_bytes = settings.max_upload_mb * 1024 * 1024
        config = Config(s3={"addressing_style": "path"}) if settings.s3_endpoint_url else None
        self._client: S3Client = boto3.client(
            "s3",
            region_name=settings.aws_region,
            endpoint_url=settings.s3_endpoint_url,
            config=config,
        )

    def download(self, key: str, target: Path) -> None:
        try:
            size = self._client.head_object(Bucket=self._bucket, Key=key)["ContentLength"]
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] == 404:
                raise PermanentError("object_missing") from exc
            raise
        if size > self._max_bytes:
            raise PermanentError("file_too_large")
        self._client.download_file(self._bucket, key, str(target))
