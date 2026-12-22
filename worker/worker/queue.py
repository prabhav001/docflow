"""Thin wrapper around SQS so the rest of the worker never touches boto3 directly."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import boto3

from worker.config import WorkerSettings

if TYPE_CHECKING:
    from mypy_boto3_sqs.client import SQSClient


@dataclass(frozen=True)
class QueueMessage:
    body: str
    receipt_handle: str
    receive_count: int


class JobQueue:
    def __init__(self, settings: WorkerSettings) -> None:
        self._settings = settings
        self._client: SQSClient = boto3.client(
            "sqs",
            region_name=settings.aws_region,
            endpoint_url=settings.sqs_endpoint_url,
        )

    def receive(self) -> list[QueueMessage]:
        """Long-poll for up to max_messages messages."""
        resp = self._client.receive_message(
            QueueUrl=self._settings.queue_url,
            MaxNumberOfMessages=self._settings.max_messages,
            WaitTimeSeconds=self._settings.wait_time_seconds,
            VisibilityTimeout=self._settings.lease_seconds,
            MessageSystemAttributeNames=["ApproximateReceiveCount"],
        )
        return [
            QueueMessage(
                body=m["Body"],
                receipt_handle=m["ReceiptHandle"],
                receive_count=int(m.get("Attributes", {}).get("ApproximateReceiveCount", "1")),
            )
            for m in resp.get("Messages", [])
        ]

    def delete(self, message: QueueMessage) -> None:
        self._client.delete_message(
            QueueUrl=self._settings.queue_url, ReceiptHandle=message.receipt_handle
        )

    def set_visibility(self, message: QueueMessage, seconds: int) -> None:
        """Extend (heartbeat) or shorten (retry sooner) a message's invisibility."""
        self._client.change_message_visibility(
            QueueUrl=self._settings.queue_url,
            ReceiptHandle=message.receipt_handle,
            VisibilityTimeout=seconds,
        )
