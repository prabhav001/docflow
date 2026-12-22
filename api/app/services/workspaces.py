import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import Problem
from app.models import Document, Membership, User, Workspace
from app.schemas import MemberOut, WorkspaceOut


async def create_workspace(
    session: AsyncSession, settings: Settings, owner_id: uuid.UUID, name: str
) -> Workspace:
    workspace = Workspace(
        name=name, owner_id=owner_id, quota_bytes=settings.default_quota_mb * 1024 * 1024
    )
    session.add(workspace)
    await session.flush()
    session.add(Membership(user_id=owner_id, workspace_id=workspace.id, role="owner"))
    return workspace


async def used_bytes(session: AsyncSession, workspace_id: uuid.UUID) -> int:
    total = await session.scalar(
        select(func.coalesce(func.sum(Document.size_bytes), 0)).where(
            Document.workspace_id == workspace_id
        )
    )
    return int(total or 0)


async def list_workspaces(session: AsyncSession, user_id: uuid.UUID) -> list[WorkspaceOut]:
    used = (
        select(func.coalesce(func.sum(Document.size_bytes), 0))
        .where(Document.workspace_id == Workspace.id)
        .scalar_subquery()
    )
    rows = await session.execute(
        select(Workspace, Membership.role, used)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(Membership.user_id == user_id)
        .order_by(Membership.created_at, Workspace.id)
    )
    return [
        WorkspaceOut(
            id=w.id, name=w.name, role=role, quota_bytes=w.quota_bytes, used_bytes=int(total)
        )
        for w, role, total in rows
    ]


async def list_members(session: AsyncSession, workspace_id: uuid.UUID) -> list[MemberOut]:
    rows = await session.execute(
        select(User.id, User.email, Membership.role)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.workspace_id == workspace_id)
        .order_by(Membership.created_at, User.id)
    )
    return [MemberOut(user_id=i, email=e, role=r) for i, e, r in rows]


async def _lock_workspace(session: AsyncSession, workspace_id: uuid.UUID) -> None:
    await session.execute(
        select(Workspace.id).where(Workspace.id == workspace_id).with_for_update()
    )


async def _ensure_another_owner(
    session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    others = await session.scalar(
        select(func.count())
        .select_from(Membership)
        .where(
            Membership.workspace_id == workspace_id,
            Membership.role == "owner",
            Membership.user_id != user_id,
        )
    )
    if not others:
        raise Problem(409, "last_owner", "A workspace must keep at least one owner")


async def set_member(
    session: AsyncSession, workspace_id: uuid.UUID, email: str, role: str
) -> MemberOut:
    """Add a registered user, or change the role of an existing member."""
    await _lock_workspace(session, workspace_id)  # serialises the last-owner check
    user = await session.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None:
        raise Problem(404, "user_not_found", "No account uses that email")
    membership = await session.get(Membership, (user.id, workspace_id))
    if membership is None:
        session.add(Membership(user_id=user.id, workspace_id=workspace_id, role=role))
    else:
        if membership.role == "owner" and role != "owner":
            await _ensure_another_owner(session, workspace_id, user.id)
        membership.role = role
    await session.commit()
    return MemberOut.model_validate({"user_id": user.id, "email": user.email, "role": role})


async def remove_member(session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID) -> None:
    await _lock_workspace(session, workspace_id)
    membership = await session.get(Membership, (user_id, workspace_id))
    if membership is None:
        raise Problem(404, "member_not_found", "Member not found")
    if membership.role == "owner":
        await _ensure_another_owner(session, workspace_id, user_id)
    await session.delete(membership)
    await session.commit()
