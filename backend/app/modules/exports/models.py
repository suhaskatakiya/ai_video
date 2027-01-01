"""SQLAlchemy ORM models for ExportRecords and immutable append-only UsageLedgerEntries."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.modules.ai.models import AdVariation, CreativeBrief
    from app.modules.assets.models import MediaAsset
    from app.modules.brands.models import Brand
    from app.modules.products.models import Product
    from app.modules.video_rendering.models import RenderJob


class UsageType(StrEnum):
    """Double-entry immutable export quota event types."""

    EXPORT_RESERVED = "captioned_export_reserved"
    EXPORT_RELEASED = "captioned_export_released"
    EXPORT_COMMITTED = "captioned_export_committed"


class ExportRecord(UUIDPrimaryKeyMixin, Base):
    """Immutable metadata record for each completed MP4 export."""

    __tablename__ = "export_records"
    __table_args__ = (
        CheckConstraint(
            "aspect_ratio IN ('9:16', '4:5', '1:1', '16:9')",
            name="ck_export_records_aspect_ratio",
        ),
        CheckConstraint("file_size > 0", name="ck_export_records_file_size_pos"),
        CheckConstraint("duration_seconds > 0", name="ck_export_records_duration_pos"),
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
        nullable=False,
    )
    render_job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("render_jobs.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
        nullable=False,
    )
    output_media_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_assets.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    export_format: Mapped[str] = mapped_column(String(16), default="mp4", nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(8), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    billing_period_month: Mapped[str] = mapped_column(String(7), index=True, nullable=False)
    first_downloaded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    brand: Mapped[Brand] = relationship(foreign_keys=[brand_id])
    product: Mapped[Product] = relationship(foreign_keys=[product_id])
    creative_brief: Mapped[CreativeBrief] = relationship(foreign_keys=[creative_brief_id])
    variation: Mapped[AdVariation] = relationship(foreign_keys=[variation_id])
    render_job: Mapped[RenderJob] = relationship(foreign_keys=[render_job_id])
    output_media: Mapped[MediaAsset] = relationship(foreign_keys=[output_media_id])


class UsageLedgerEntry(UUIDPrimaryKeyMixin, Base):
    """Append-only usage ledger. Never update or delete historical rows."""

    __tablename__ = "usage_ledger_entries"
    __table_args__ = (
        CheckConstraint(
            "usage_type IN ('captioned_export_reserved', "
            "'captioned_export_released', 'captioned_export_committed')",
            name="ck_usage_ledger_type",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    subscription_plan: Mapped[str] = mapped_column(String(32), nullable=False)
    usage_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    render_job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("render_jobs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    export_record_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("export_records.id", ondelete="RESTRICT"),
        nullable=True,
    )
    billing_period_month: Mapped[str] = mapped_column(String(7), index=True, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
