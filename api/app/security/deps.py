"""Authentication and tenant scoping.

The workspace id used by every query comes from a verified membership row,
never directly from the request.
"""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

import structlog
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_session
from app.errors import Problem
from app.models import ROLES, Membership, User
from app.security.tokens import decode_access_token

bearer = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _unauthorized() -> Problem:
    return Problem(
        401, "unauthorized", "Missing or invalid access token", {"WWW-Authenticate": "Bearer"}
    )


async def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: SessionDep,
    settings: SettingsDep,
) -> User:
    if credentials is None:
        raise _unauthorized()
    user_id = decode_access_token(credentials.credentials, settings.jwt_secret)
    if user_id is None:
        raise _unauthorized()
    user = await session.get(User, user_id)
    if user is None:
        raise _unauthorized()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


@dataclass(frozen=True)
class WorkspaceContext:
    workspace_id: uuid.UUID
    user_id: uuid.UUID
    role: str


async def load_membership(
    session: AsyncSession, user_id: uuid.UUID, workspace_id: uuid.UUID, min_role: str
) -> WorkspaceContext:
    membership = await session.get(Membership, (user_id, workspace_id))
    if membership is None:
        # 404, not 403: outsiders must not learn that the workspace exists.
        raise Problem(404, "workspace_not_found", "Workspace not found")
    if ROLES.index(membership.role) < ROLES.index(min_role):
        raise Problem(403, "forbidden", f"This action needs the {min_role} role")
    structlog.contextvars.bind_contextvars(workspace_id=str(workspace_id))
    return WorkspaceContext(workspace_id, user_id, membership.role)


def workspace_member(min_role: str = "viewer") -> Callable[..., Awaitable[WorkspaceContext]]:
    """Scope a request to the X-Workspace-Id workspace (default: the user's first one)."""

    async def dependency(
        user: CurrentUser,
        session: SessionDep,
        x_workspace_id: Annotated[uuid.UUID | None, Header()] = None,
    ) -> WorkspaceContext:
        workspace_id = x_workspace_id
        if workspace_id is None:
            workspace_id = await session.scalar(
                select(Membership.workspace_id)
                .where(Membership.user_id == user.id)
                .order_by(Membership.created_at, Membership.workspace_id)
                .limit(1)
            )
            if workspace_id is None:
                raise Problem(404, "workspace_not_found", "Workspace not found")
        return await load_membership(session, user.id, workspace_id, min_role)

    return dependency


Viewer = Annotated[WorkspaceContext, Depends(workspace_member("viewer"))]
Editor = Annotated[WorkspaceContext, Depends(workspace_member("editor"))]
