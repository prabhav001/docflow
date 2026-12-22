import uuid
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import Problem
from app.models import RefreshToken, User
from app.security.passwords import hash_password, verify_password
from app.security.tokens import hash_refresh_token, new_refresh_token
from app.services.workspaces import create_workspace

log = structlog.get_logger()


async def register(
    session: AsyncSession,
    settings: Settings,
    email: str,
    password: str,
    workspace_name: str | None,
) -> User:
    user = User(email=email.lower(), password_hash=await hash_password(password))
    session.add(user)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise Problem(409, "email_taken", "An account with this email already exists") from None
    default_name = f"{email.split('@')[0]}'s workspace"[:100]
    await create_workspace(session, settings, user.id, workspace_name or default_name)
    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> User:
    user = await session.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if not await verify_password(user.password_hash if user else None, password) or user is None:
        raise Problem(401, "invalid_credentials", "Wrong email or password")
    return user


def issue_refresh_token(
    session: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    family_id: uuid.UUID | None = None,
) -> str:
    token = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user_id,
            family_id=family_id or uuid.uuid4(),
            token_hash=hash_refresh_token(token),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
        )
    )
    return token


async def _revoke_family(session: AsyncSession, family_id: uuid.UUID) -> None:
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )


async def rotate(session: AsyncSession, settings: Settings, token: str | None) -> tuple[User, str]:
    """Exchange a refresh token for a new one. Replaying an old token kills the family."""
    invalid = Problem(401, "invalid_refresh_token", "Please sign in again")
    if not token:
        raise invalid
    row = await session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(token))
        .with_for_update()
    )
    if row is None:
        raise invalid
    if row.revoked_at is not None:
        log.warning("auth.refresh_token_reuse", user_id=str(row.user_id))
        await _revoke_family(session, row.family_id)
        await session.commit()
        raise invalid
    user = await session.get(User, row.user_id)
    if row.expires_at <= datetime.now(UTC) or user is None:
        raise invalid
    row.revoked_at = datetime.now(UTC)
    return user, issue_refresh_token(session, settings, user.id, row.family_id)


async def logout(session: AsyncSession, token: str | None) -> None:
    if not token:
        return
    family_id = await session.scalar(
        select(RefreshToken.family_id).where(RefreshToken.token_hash == hash_refresh_token(token))
    )
    if family_id:
        await _revoke_family(session, family_id)
        await session.commit()
