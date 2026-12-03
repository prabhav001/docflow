"""Queue message schemas.

This package is the single source of truth for messages exchanged between the
outbox relay and the workers. Bump ``schema_version`` (and keep the old reader)
for any breaking change.
"""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ProcessDocument(BaseModel):
    """Ask a worker to process one uploaded document."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    type: Literal["document.process"] = "document.process"
    message_id: UUID
    document_id: UUID
    workspace_id: UUID
    trace_parent: str | None = None  # W3C trace context, propagated API -> worker
