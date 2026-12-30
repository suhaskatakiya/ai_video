"""SQLAlchemy ORM model for asynchronous Remotion/FFmpeg RenderJobs."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.modules.ai.models import AdVariation, CreativeBrief
    from app.modules.approvals.models import ApprovalItem
    from app.modules.assets.models import MediaAsset
    from app.modules.brands.models import Brand
    from app.modules.products.models import Product


class RenderJobStatus(StrEnum):
    """Lifecycle states of a queued render job."""

    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RenderJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable-manifest asynchronous video rendering job."""

    __tablename__ = "render_jobs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "idempotency_key", name="uq_render_jobs_ws_idempotency"),
        CheckConstraint(
            "status IN ('queued', 'processing', 'completed', 'failed', 'cancelled')",
            name="ck_render_jobs_status",
        ),
        CheckConstraint(
            "aspect_ratio IN ('9:16', '4:5', '1:1', '16:9')",
            name="ck_render_jobs_aspect_ratio",
        ),
        CheckConstraint("progress >= 0 AND progress <= 100", name="ck_render_jobs_progress_range"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    brand_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("brands.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    product_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    creative_brief_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("creative_briefs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    variation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ad_variations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    approval_item_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("approval_items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    source_media_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_assets.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    output_media_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_assets.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    requested_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default=RenderJobStatus.QUEUED.value, index=True, nullable=False
    )
    aspect_ratio: Mapped[str] = mapped_column(String(8), nullable=False)
    render_manifest: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    source_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    output_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    worker_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    billing_period_month: Mapped[str] = mapped_column(String(7), index=True, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    brand: Mapped[Brand] = relationship(foreign_keys=[brand_id])
    product: Mapped[Product] = relationship(foreign_keys=[product_id])
    creative_brief: Mapped[CreativeBrief] = relationship(foreign_keys=[creative_brief_id])
    variation: Mapped[AdVariation] = relationship(foreign_keys=[variation_id])
    approval_item: Mapped[ApprovalItem] = relationship(foreign_keys=[approval_item_id])
    source_media: Mapped[MediaAsset] = relationship(foreign_keys=[source_media_id])
    output_media: Mapped[MediaAsset | None] = relationship(foreign_keys=[output_media_id])
