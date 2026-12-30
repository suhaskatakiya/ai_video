"""SQLAlchemy ORM models for ApprovalQueues, ApprovalItems, ReviewComments, and History."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.modules.ai.models import AdVariation
    from app.modules.brands.models import Brand
    from app.modules.users.models import User


class ApprovalState(StrEnum):
    """Explicit workflow states for approval items."""

    PENDING_REVIEW = "pending_review"
    CHANGES_REQUESTED = "changes_requested"
    APPROVED = "approved"
    REJECTED = "rejected"


class CommentType(StrEnum):
    """Classification of review comments recorded in an item's timeline."""

    COMMENT = "comment"
    CHANGE_REQUEST = "change_request"
    REJECTION = "rejection"
    OVERRIDE = "override"
    SUBMISSION = "submission"


class ApprovalQueue(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Workspace-scoped review queue (Starter max 1; Agency max 5)."""

    __tablename__ = "approval_queues"
    __table_args__ = (UniqueConstraint("workspace_id", "slug", name="uq_approval_queues_ws_slug"),)

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    brand_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("brands.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(140), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    brand: Mapped[Brand | None] = relationship(foreign_keys=[brand_id])
    items: Mapped[list[ApprovalItem]] = relationship(
        back_populates="queue",
        foreign_keys="ApprovalItem.queue_id",
    )


class ApprovalItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Links an AdVariation to an ApprovalQueue with state, checklist, and override audit."""

    __tablename__ = "approval_items"
    __table_args__ = (
        UniqueConstraint("queue_id", "variation_id", name="uq_approval_items_queue_variation"),
        CheckConstraint(
            "state IN ('pending_review', 'changes_requested', 'approved', 'rejected')",
            name="ck_approval_items_state",
        ),
        CheckConstraint("submission_count >= 1", name="ck_approval_items_submission_count_pos"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    queue_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("approval_queues.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    variation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ad_variations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    submitted_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    decided_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    override_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    state: Mapped[str] = mapped_column(
        String(24), default=ApprovalState.PENDING_REVIEW.value, index=True, nullable=False
    )
    submission_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    latest_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    authenticity_checklist: Mapped[dict[str, bool] | None] = mapped_column(JSONB, nullable=True)
    override_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    queue: Mapped[ApprovalQueue] = relationship(back_populates="items", foreign_keys=[queue_id])
    variation: Mapped[AdVariation] = relationship(foreign_keys=[variation_id])
    submitted_by: Mapped[User | None] = relationship(foreign_keys=[submitted_by_user_id])
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_user_id])
    override_by: Mapped[User | None] = relationship(foreign_keys=[override_by_user_id])
    comments: Mapped[list[ReviewComment]] = relationship(
        back_populates="approval_item",
        cascade="all, delete-orphan",
        order_by="ReviewComment.created_at.asc()",
    )
    history_events: Mapped[list[ApprovalHistoryEvent]] = relationship(
        back_populates="approval_item",
        cascade="all, delete-orphan",
        order_by="ApprovalHistoryEvent.created_at.asc()",
    )


class ReviewComment(UUIDPrimaryKeyMixin, Base):
    """Immutable timestamped reviewer comment linked to an ApprovalItem."""

    __tablename__ = "review_comments"
    __table_args__ = (
        CheckConstraint(
            "comment_type IN ('comment', 'change_request', 'rejection', 'override', 'submission')",
            name="ck_review_comments_type",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    approval_item_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("approval_items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    author_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    comment_type: Mapped[str] = mapped_column(
        String(24), default=CommentType.COMMENT.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    approval_item: Mapped[ApprovalItem] = relationship(back_populates="comments")
    author: Mapped[User | None] = relationship(foreign_keys=[author_user_id])


class ApprovalHistoryEvent(UUIDPrimaryKeyMixin, Base):
    """Append-only state-change and override audit log for an ApprovalItem."""

    __tablename__ = "approval_history_events"

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    approval_item_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("approval_items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    from_state: Mapped[str | None] = mapped_column(String(24), nullable=True)
    to_state: Mapped[str | None] = mapped_column(String(24), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    approval_item: Mapped[ApprovalItem] = relationship(back_populates="history_events")
    actor: Mapped[User | None] = relationship(foreign_keys=[actor_user_id])
