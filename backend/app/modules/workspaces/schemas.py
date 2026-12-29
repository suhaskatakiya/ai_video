"""Pydantic schemas for multi-tenant workspaces and memberships."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.users.schemas import UserSummary
from app.modules.workspaces.models import WorkspacePlan, WorkspaceRole, WorkspaceStatus


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Workspace name must be at least 2 characters long.")
        return cleaned


class WorkspaceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    status: WorkspaceStatus | None = None

    @field_validator("name")
    @classmethod
    def strip_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Workspace name must be at least 2 characters long.")
        return cleaned


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    owner_id: UUID
    plan: WorkspacePlan
    status: WorkspaceStatus
    created_at: datetime
    updated_at: datetime
    role: WorkspaceRole | None = None


class WorkspaceMemberResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    user_id: UUID
    role: WorkspaceRole
    joined_at: datetime
    user: UserSummary
