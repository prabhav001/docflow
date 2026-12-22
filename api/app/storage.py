"""S3 access for the API: it signs URLs and checks objects but never reads file bytes."""

import asyncio
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import Settings, get_settings

if TYPE_CHECKING:
    from mypy_boto3_s3.client import S3Client


@dataclass(frozen=True)
class PresignedUpload:
    url: str
    fields: dict[str, str]


class Storage:
    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.s3_bucket
        self._expiry = settings.upload_url_expiry_seconds
        self._client = self._make_client(settings, settings.s3_endpoint_url)
        # Signing is local, so a second client can sign for the browser-facing host.
        public = settings.s3_public_endpoint_url
        self._signer = self._make_client(settings, public) if public else self._client

    @staticmethod
    def _make_client(settings: Settings, endpoint: str | None) -> "S3Client":
        options: dict[str, Any] = {"signature_version": "s3v4"}
        if endpoint:
            options["s3"] = {"addressing_style": "path"}
        return boto3.client(
            "s3",
            region_name=settings.aws_region,
            endpoint_url=endpoint,
            config=Config(**options),
        )

    def presign_upload(self, key: str, content_type: str, size_bytes: int) -> PresignedUpload:
        post = self._signer.generate_presigned_post(
            Bucket=self._bucket,
            Key=key,
            Fields={"Content-Type": content_type},
            # S3 itself rejects anything bigger than the declared size.
            Conditions=[
                {"Content-Type": content_type},
                ["content-length-range", 1, size_bytes],
            ],
            ExpiresIn=self._expiry,
        )
        return PresignedUpload(url=post["url"], fields=post["fields"])

    async def object_size(self, key: str) -> int | None:
        def head() -> int | None:
            try:
                return self._client.head_object(Bucket=self._bucket, Key=key)["ContentLength"]
            except ClientError as exc:
                if exc.response["ResponseMetadata"]["HTTPStatusCode"] == 404:
                    return None
                raise

        return await asyncio.to_thread(head)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket, Key=key)


@lru_cache
def get_storage() -> Storage:
    return Storage(get_settings())
