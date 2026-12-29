"""Workspaces domain service enforcing multi-tenant isolation and slug uniqueness."""

import re
import secrets
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError
from app.modules.users.models import User
from app.modules.users.schemas import UserSummary
from app.modules.workspaces.models import (
    Workspace,
    WorkspaceMember,
    WorkspacePlan,
    WorkspaceRole,
    WorkspaceStatus,
)
from app.modules.workspaces.schemas import (
    WorkspaceCreateRequest,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    base = (base[:80] or "workspace").strip("-")
    return base


def generate_unique_workspace_slug(db: Session, name: str) -> str:
    """Create a collision-free URL-safe slug for a workspace."""
    base = _slugify(name)
    candidate = base
    exists = db.execute(select(Workspace.id).where(Workspace.slug == candidate)).first()
    if not exists:
        return candidate

    for _ in range(10):
        suffix = secrets.token_hex(3)
        candidate = f"{base}-{suffix}"
        if not db.execute(select(Workspace.id).where(Workspace.slug == candidate)).first():
            return candidate
    raise ConflictError("Could not generate a unique workspace slug. Please try another name.")


def to_workspace_response(workspace: Workspace, role: str | None = None) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        slug=workspace.slug,
        owner_id=workspace.owner_id,
        plan=WorkspacePlan(workspace.plan),
        status=WorkspaceStatus(workspace.status),
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
        role=WorkspaceRole(role) if role else None,
    )


class WorkspaceService:
    """Manages workspace provisioning, updates, and membership listings."""

    @staticmethod
    def create_workspace(
        db: Session,
        *,
        owner: User,
        payload: WorkspaceCreateRequest,
        commit: bool = True,
    ) -> tuple[Workspace, WorkspaceMember]:
        slug = generate_unique_workspace_slug(db, payload.name)
        workspace = Workspace(
            name=payload.name,
            slug=slug,
            owner_id=owner.id,
            plan=WorkspacePlan.STARTER.value,
            status=WorkspaceStatus.ACTIVE.value,
        )
        db.add(workspace)
        db.flush()

        membership = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=owner.id,
            role=WorkspaceRole.OWNER.value,
        )
        db.add(membership)
        db.flush()

        if commit:
            db.commit()
            db.refresh(workspace)
            db.refresh(membership)

        return workspace, membership

    @staticmethod
    def list_user_workspaces(db: Session, *, user_id: UUID) -> list[WorkspaceResponse]:
        rows = db.execute(
            select(Workspace, WorkspaceMember.role)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
            .where(WorkspaceMember.user_id == user_id)
            .order_by(Workspace.created_at.asc())
        ).all()
        return [to_workspace_response(workspace, role) for workspace, role in rows]

    @staticmethod
    def update_workspace(
        db: Session,
        *,
        workspace: Workspace,
        role: str,
        payload: WorkspaceUpdateRequest,
    ) -> WorkspaceResponse:
        if payload.name is not None:
            workspace.name = payload.name
        if payload.status is not None:
            workspace.status = payload.status.value
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
        return to_workspace_response(workspace, role)

    @staticmethod
    def list_members(db: Session, *, workspace_id: UUID) -> list[WorkspaceMemberResponse]:
        members = (
            db.execute(
                select(WorkspaceMember)
                .options(joinedload(WorkspaceMember.user))
                .where(WorkspaceMember.workspace_id == workspace_id)
                .order_by(WorkspaceMember.joined_at.asc())
            )
            .scalars()
            .all()
        )
        return [
            WorkspaceMemberResponse(
                id=member.id,
                workspace_id=member.workspace_id,
                user_id=member.user_id,
                role=WorkspaceRole(member.role),
                joined_at=member.joined_at,
                user=UserSummary.model_validate(member.user),
            )
            for member in members
        ]
