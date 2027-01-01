"""SQLAlchemy ORM model for lightweight, privacy-conscious pilot feedback."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin, utc_now


class FeedbackCategory(StrEnum):
    ONBOARDING = "onboarding"
    CREATIVE_QUALITY = "creative_quality"
    GENERATED_HOOKS = "generated_hooks"
    CAPTION_ACCURACY = "caption_accuracy"
    VIDEO_RENDERING = "video_rendering"
    EXPORT_EXPERIENCE = "export_experience"
    OVERALL_USEFULNESS = "overall_usefulness"


class PilotFeedback(UUIDPrimaryKeyMixin, Base):
    """Stores founder feedback scoped strictly to workspace context (no extra PII)."""

    __tablename__ = "pilot_feedback"
    __table_args__ = (
        CheckConstraint(
            "category IN ('onboarding', 'creative_quality', 'generated_hooks', "
            "'caption_accuracy', 'video_rendering', 'export_experience', 'overall_usefulness')",
            name="ck_pilot_feedback_category",
        ),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_pilot_feedback_rating_range"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    submitted_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    product_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
    )
    creative_brief_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("creative_briefs.id", ondelete="SET NULL"),
        nullable=True,
    )
    export_record_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("export_records.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
