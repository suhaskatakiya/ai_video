"""SQLAlchemy ORM models for multi-tenant Workspaces and WorkspaceMember RBAC."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.modules.users.models import User


class WorkspaceRole(StrEnum):
    """Hierarchical workspace RBAC roles."""

    OWNER = "OWNER"
    ADMIN = "ADMIN"
    EDITOR = "EDITOR"
    VIEWER = "VIEWER"


class WorkspacePlan(StrEnum):
    """Commercial subscription tier codes."""

    STARTER = "starter"
    AGENCY = "agency"


class WorkspaceStatus(StrEnum):
    """Lifecycle states for a tenant workspace."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    ARCHIVED = "archived"


class Workspace(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Independent customer tenant boundary."""

    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint("plan IN ('starter', 'agency')", name="ck_workspaces_plan"),
        CheckConstraint(
            "status IN ('active', 'suspended', 'archived')",
            name="ck_workspaces_status",
        ),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(140), unique=True, index=True, nullable=False)
    owner_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    plan: Mapped[str] = mapped_column(
        String(32), default=WorkspacePlan.STARTER.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default=WorkspaceStatus.ACTIVE.value, nullable=False
    )

    owner: Mapped[User] = relationship(back_populates="owned_workspaces", foreign_keys=[owner_id])
    members: Mapped[list[WorkspaceMember]] = relationship(
        back_populates="workspace",
        cascade="all, delete-orphan",
    )


class WorkspaceMember(UUIDPrimaryKeyMixin, Base):
    """Associates a User with a Workspace and an explicit RBAC role."""

    __tablename__ = "workspace_members"
    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id", name="uq_workspace_members_workspace_user"),
        CheckConstraint(
            "role IN ('OWNER', 'ADMIN', 'EDITOR', 'VIEWER')",
            name="ck_workspace_members_role",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    workspace: Mapped[Workspace] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="memberships")
