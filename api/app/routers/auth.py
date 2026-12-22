from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response, status

from app.config import Settings
from app.models import User
from app.ratelimit import limiter
from app.schemas import LoginRequest, MeResponse, RegisterRequest, TokenResponse, UserOut
from app.security.deps import CurrentUser, SessionDep, SettingsDep
from app.security.tokens import create_access_token
from app.services import auth as service
from app.services.workspaces import list_workspaces

router = APIRouter(prefix="/v1/auth", tags=["auth"])

COOKIE = "docflow_refresh"
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE)]


def limit_auth(request: Request, settings: SettingsDep) -> None:
    client = request.client.host if request.client else "unknown"
    limiter.check(f"auth:{client}", settings.auth_rate_per_minute)


def _signed_in(response: Response, settings: Settings, user: User, refresh: str) -> TokenResponse:
    response.set_cookie(
        COOKIE,
        refresh,
        max_age=settings.refresh_token_days * 86400,
        path="/v1/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    return TokenResponse(
        access_token=create_access_token(
            user.id, settings.jwt_secret, settings.access_token_minutes
        ),
        expires_in=settings.access_token_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(limit_auth)])
async def register(
    body: RegisterRequest, response: Response, session: SessionDep, settings: SettingsDep
) -> TokenResponse:
    user = await service.register(session, settings, body.email, body.password, body.workspace_name)
    refresh = service.issue_refresh_token(session, settings, user.id)
    await session.commit()
    return _signed_in(response, settings, user, refresh)


@router.post("/login", dependencies=[Depends(limit_auth)])
async def login(
    body: LoginRequest, response: Response, session: SessionDep, settings: SettingsDep
) -> TokenResponse:
    user = await service.authenticate(session, body.email, body.password)
    refresh = service.issue_refresh_token(session, settings, user.id)
    await session.commit()
    return _signed_in(response, settings, user, refresh)


@router.post("/refresh")
async def refresh(
    response: Response, session: SessionDep, settings: SettingsDep, token: RefreshCookie = None
) -> TokenResponse:
    user, new_token = await service.rotate(session, settings, token)
    await session.commit()
    return _signed_in(response, settings, user, new_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response, session: SessionDep, token: RefreshCookie = None) -> None:
    await service.logout(session, token)
    response.delete_cookie(COOKIE, path="/v1/auth")


@router.get("/me")
async def me(user: CurrentUser, session: SessionDep) -> MeResponse:
    return MeResponse(
        user=UserOut.model_validate(user),
        workspaces=await list_workspaces(session, user.id),
    )
