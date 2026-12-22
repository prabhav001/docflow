"""Create the upload bucket in the local object store: python -m app.jobs.create_bucket

For Compose only. On AWS the bucket is infrastructure and this is never run.
"""

import time

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import get_settings

ATTEMPTS = 30


def main() -> None:
    settings = get_settings()
    if not settings.s3_endpoint_url:
        raise SystemExit("S3_ENDPOINT_URL is empty: refusing to create buckets on AWS")
    s3 = boto3.client("s3", region_name=settings.aws_region, endpoint_url=settings.s3_endpoint_url)
    for attempt in range(1, ATTEMPTS + 1):
        try:
            if settings.s3_bucket not in {b["Name"] for b in s3.list_buckets()["Buckets"]}:
                s3.create_bucket(
                    Bucket=settings.s3_bucket,
                    CreateBucketConfiguration={"LocationConstraint": settings.aws_region},  # type: ignore[typeddict-item]
                )
            print(f"bucket {settings.s3_bucket} is ready")
            return
        except (BotoCoreError, ClientError):
            if attempt == ATTEMPTS:
                raise
            time.sleep(2)  # the store is still starting


if __name__ == "__main__":
    main()
