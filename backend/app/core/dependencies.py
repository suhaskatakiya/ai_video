"""Reusable authentication, tenant workspace, and RBAC dependencies."""

from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.csrf import enforce_csrf_for_cookies
from app.core.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole


@dataclass(frozen=True)
class WorkspaceContext:
    """Verified tenant boundary attached to every workspace-scoped endpoint."""

    user: User
    workspace: Workspace
    membership: WorkspaceMember

    @property
    def role(self) -> WorkspaceRole:
        return WorkspaceRole(self.membership.role)


def _extract_access_token(request: Request, settings: Settings) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return request.cookies.get(settings.access_cookie_name)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Verify JWT access token (Bearer or HttpOnly cookie) and return active User."""
    enforce_csrf_for_cookies(request, settings)

    token = _extract_access_token(request, settings)
    if not token:
        raise UnauthorizedError("Authentication required.", error_code="missing_token")

    claims = decode_access_token(token, settings=settings)
    user = db.get(User, claims.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Invalid or inactive account.", error_code="invalid_account")

    return user


def _resolve_workspace_id(request: Request, workspace_id: UUID | None = None) -> UUID:
    if workspace_id is not None:
        return workspace_id
    path_value = request.path_params.get("workspace_id")
    if path_value:
        try:
            return UUID(str(path_value))
        except ValueError as exc:
            raise NotFoundError("Workspace not found.") from exc
    header_value = request.headers.get("X-Workspace-ID")
    if header_value:
        try:
            return UUID(header_value.strip())
        except ValueError as exc:
            raise NotFoundError("Workspace not found.") from exc
    raise NotFoundError("Workspace identifier is required.")


def get_current_workspace(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceContext:
    """Resolve workspace and strictly verify the authenticated user belongs to it."""
    target_workspace_id = _resolve_workspace_id(request)
    row = db.execute(
        select(Workspace, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(
            Workspace.id == target_workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    ).first()

    if row is None:
        # Return 404 to avoid leaking whether another tenant's workspace ID exists.
        raise NotFoundError("Workspace not found.")

    workspace, membership = row
    return WorkspaceContext(user=current_user, workspace=workspace, membership=membership)


def require_workspace_role(*allowed_roles: WorkspaceRole):
    """Dependency factory enforcing workspace RBAC role membership."""
    allowed_values = {role.value for role in allowed_roles}

    def _checker(context: WorkspaceContext = Depends(get_current_workspace)) -> WorkspaceContext:
        if context.membership.role not in allowed_values:
            raise ForbiddenError(
                "You do not have permission to perform this action in this workspace.",
                error_code="insufficient_role",
            )
        return context

    return _checker
