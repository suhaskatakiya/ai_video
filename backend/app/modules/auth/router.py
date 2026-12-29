from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.csrf import enforce_csrf_for_cookies
from app.core.dependencies import get_current_user
from app.core.exceptions import UnauthorizedError
from app.core.rate_limit import rate_limit_auth
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.auth.schemas import (
    AuthMeResponse,
    AuthSessionResponse,
    LoginRequest,
    LogoutResponse,
    RefreshRequest,
    RegisterRequest,
)
from app.modules.auth.service import AuthService, IssuedTokenBundle
from app.modules.users.models import User
from app.modules.users.schemas import UserPublic
from app.modules.workspaces.service import WorkspaceService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookies(response: Response, bundle: IssuedTokenBundle, settings: Settings) -> None:
    domain = settings.auth_cookie_domain.strip() or None
    secure = settings.effective_cookie_secure
    samesite = settings.auth_cookie_samesite

    response.set_cookie(
        key=settings.access_cookie_name,
        value=bundle.access_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        domain=domain,
        path="/",
        max_age=settings.access_token_expire_minutes * 60,
    )
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=bundle.refresh_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        domain=domain,
        path=f"{settings.api_v1_prefix}/auth",
        max_age=settings.refresh_token_expire_days * 24 * 3600,
    )
    # Readable double-submit CSRF token matched against X-CSRF-Token header.
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=bundle.csrf_token,
        httponly=False,
        secure=secure,
        samesite=samesite,
        domain=domain,
        path="/",
        max_age=settings.refresh_token_expire_days * 24 * 3600,
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    domain = settings.auth_cookie_domain.strip() or None
    response.delete_cookie(key=settings.access_cookie_name, path="/", domain=domain)
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=f"{settings.api_v1_prefix}/auth",
        domain=domain,
    )
    response.delete_cookie(key=settings.csrf_cookie_name, path="/", domain=domain)


@router.get("/status", response_model=ModuleStatusResponse)
async def get_auth_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="auth",
        status="active",
        planned_phase="Phase 2",
        summary=(
            "Argon2id password hashing, short-lived JWT access tokens, rotating refresh "
            "tokens with reuse detection, HttpOnly cookies, and CSRF protection."
        ),
        capabilities=["register", "login", "refresh_token", "logout", "me"],
    )


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth("register"))],
    summary="Register account and provision default workspace",
)
async def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    user, bundle = AuthService.register(db, payload=payload, settings=settings)
    _set_auth_cookies(response, bundle, settings)
    workspaces = WorkspaceService.list_user_workspaces(db, user_id=user.id)
    return AuthSessionResponse(
        user=UserPublic.model_validate(user),
        workspaces=workspaces,
        default_workspace=workspaces[0] if workspaces else None,
        access_token_expires_at=bundle.access_token_expires_at,
    )


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[Depends(rate_limit_auth("login"))],
    summary="Authenticate and issue session cookies",
)
async def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    user, bundle = AuthService.login(db, payload=payload, settings=settings)
    _set_auth_cookies(response, bundle, settings)
    workspaces = WorkspaceService.list_user_workspaces(db, user_id=user.id)
    return AuthSessionResponse(
        user=UserPublic.model_validate(user),
        workspaces=workspaces,
        default_workspace=workspaces[0] if workspaces else None,
        access_token_expires_at=bundle.access_token_expires_at,
    )


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    dependencies=[Depends(rate_limit_auth("refresh"))],
    summary="Rotate refresh token and issue a new access token",
)
async def refresh_session(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    enforce_csrf_for_cookies(request, settings)
    raw_refresh = request.cookies.get(settings.refresh_cookie_name) or (
        payload.refresh_token if payload else None
    )
    if not raw_refresh:
        _clear_auth_cookies(response, settings)
        raise UnauthorizedError("Refresh token is required.", error_code="missing_refresh_token")

    try:
        user, bundle = AuthService.refresh(
            db, raw_refresh_token=raw_refresh, settings=settings
        )
    except UnauthorizedError:
        _clear_auth_cookies(response, settings)
        raise

    _set_auth_cookies(response, bundle, settings)
    workspaces = WorkspaceService.list_user_workspaces(db, user_id=user.id)
    return AuthSessionResponse(
        user=UserPublic.model_validate(user),
        workspaces=workspaces,
        default_workspace=workspaces[0] if workspaces else None,
        access_token_expires_at=bundle.access_token_expires_at,
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Revoke active refresh token family and clear cookies",
)
async def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    enforce_csrf_for_cookies(request, settings)
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    AuthService.logout(db, raw_refresh_token=raw_refresh)
    _clear_auth_cookies(response, settings)
    return LogoutResponse()


@router.get("/me", response_model=AuthMeResponse, summary="Get authenticated user and workspaces")
async def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthMeResponse:
    workspaces = WorkspaceService.list_user_workspaces(db, user_id=current_user.id)
    return AuthMeResponse(user=UserPublic.model_validate(current_user), workspaces=workspaces)
