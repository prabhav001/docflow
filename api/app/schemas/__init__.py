import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Role = Literal["viewer", "editor", "owner"]
DocumentStatus = Literal["PENDING_UPLOAD", "QUEUED", "PROCESSING", "READY", "FAILED"]
SearchMode = Literal["keyword", "semantic", "hybrid"]
ContentType = Literal["application/pdf", "image/png", "image/jpeg"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    workspace_name: str | None = Field(default=None, min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: UserOut


class WorkspaceOut(BaseModel):
    id: uuid.UUID
    name: str
    role: Role
    quota_bytes: int
    used_bytes: int


class MeResponse(BaseModel):
    user: UserOut
    workspaces: list[WorkspaceOut]


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class MemberAdd(BaseModel):
    email: EmailStr
    role: Role = "viewer"


class MemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    role: Role


class UploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(gt=0)
    content_type: ContentType
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class UploadTarget(BaseModel):
    url: str
    fields: dict[str, str]


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    status: DocumentStatus
    page_count: int | None
    attempts: int
    error_code: str | None
    created_at: datetime
    updated_at: datetime


class UploadResponse(BaseModel):
    document: DocumentOut
    upload: UploadTarget | None = Field(
        description="Pre-signed POST; null when the file is already uploaded (deduplicated)"
    )


class AttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt: int
    worker_id: str
    started_at: datetime
    finished_at: datetime | None
    outcome: str | None
    error: str | None


class DocumentDetail(DocumentOut):
    history: list[AttemptOut]


class DocumentPage(BaseModel):
    items: list[DocumentOut]
    next_cursor: str | None


class SnippetPart(BaseModel):
    text: str
    match: bool


class SearchHit(BaseModel):
    document_id: uuid.UUID
    filename: str
    page: int
    score: float
    snippet: list[SnippetPart]


class SearchResponse(BaseModel):
    query: str
    mode: SearchMode
    hits: list[SearchHit]


class Problem(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    request_id: str | None
