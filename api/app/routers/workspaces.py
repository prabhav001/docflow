import uuid

from fastapi import APIRouter, status

from app.schemas import MemberAdd, MemberOut, WorkspaceCreate, WorkspaceOut
from app.security.deps import CurrentUser, SessionDep, SettingsDep, load_membership
from app.services import workspaces as service

router = APIRouter(prefix="/v1/workspaces", tags=["workspaces"])


@router.get("")
async def list_workspaces(user: CurrentUser, session: SessionDep) -> list[WorkspaceOut]:
    return await service.list_workspaces(session, user.id)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_workspace(
    body: WorkspaceCreate, user: CurrentUser, session: SessionDep, settings: SettingsDep
) -> WorkspaceOut:
    workspace = await service.create_workspace(session, settings, user.id, body.name)
    await session.commit()
    return WorkspaceOut(
        id=workspace.id,
        name=workspace.name,
        role="owner",
        quota_bytes=workspace.quota_bytes,
        used_bytes=0,
    )


@router.get("/{workspace_id}/members")
async def list_members(
    workspace_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> list[MemberOut]:
    await load_membership(session, user.id, workspace_id, "viewer")
    return await service.list_members(session, workspace_id)


@router.post("/{workspace_id}/members")
async def set_member(
    workspace_id: uuid.UUID, body: MemberAdd, user: CurrentUser, session: SessionDep
) -> MemberOut:
    await load_membership(session, user.id, workspace_id, "owner")
    return await service.set_member(session, workspace_id, body.email, body.role)


@router.delete("/{workspace_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    workspace_id: uuid.UUID, user_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> None:
    await load_membership(session, user.id, workspace_id, "owner")
    await service.remove_member(session, workspace_id, user_id)
