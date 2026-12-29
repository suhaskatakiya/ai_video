from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import (
    WorkspaceContext,
    get_current_user,
    get_current_workspace,
    require_workspace_role,
)
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.users.models import User
from app.modules.workspaces.models import WorkspaceRole
from app.modules.workspaces.schemas import (
    WorkspaceCreateRequest,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from app.modules.workspaces.service import WorkspaceService, to_workspace_response

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_workspaces_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="workspaces",
        status="active",
        planned_phase="Phase 2",
        summary="Multi-tenant workspace boundary, memberships, and RBAC enforcement.",
        capabilities=["list_workspaces", "create_workspace", "update_workspace", "list_members"],
    )


@router.get("", response_model=list[WorkspaceResponse], summary="List user workspaces")
async def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkspaceResponse]:
    return WorkspaceService.list_user_workspaces(db, user_id=current_user.id)


@router.post(
    "",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new tenant workspace",
)
async def create_workspace(
    payload: WorkspaceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    workspace, membership = WorkspaceService.create_workspace(
        db, owner=current_user, payload=payload
    )
    return to_workspace_response(workspace, membership.role)


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    summary="Get workspace details (membership required)",
)
async def get_workspace(
    workspace_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
) -> WorkspaceResponse:
    _ = workspace_id
    return to_workspace_response(context.workspace, context.membership.role)


@router.patch(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    summary="Update workspace (OWNER or ADMIN required)",
)
async def update_workspace(
    workspace_id: UUID,
    payload: WorkspaceUpdateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    _ = workspace_id
    return WorkspaceService.update_workspace(
        db,
        workspace=context.workspace,
        role=context.membership.role,
        payload=payload,
    )


@router.get(
    "/{workspace_id}/members",
    response_model=list[WorkspaceMemberResponse],
    summary="List workspace members (membership required)",
)
async def list_workspace_members(
    workspace_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[WorkspaceMemberResponse]:
    _ = workspace_id
    return WorkspaceService.list_members(db, workspace_id=context.workspace.id)
