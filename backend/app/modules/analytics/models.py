"""SQLAlchemy ORM models for creative performance imports and variation metric snapshots."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class ImportSource(StrEnum):
    META_CSV = "meta_csv"


class ImportStatus(StrEnum):
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"


class AnalyticsImport(UUIDPrimaryKeyMixin, Base):
    """Audit record for a Meta Ads Manager CSV import batch."""

    __tablename__ = "analytics_imports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed', 'completed_with_errors', 'failed')",
            name="ck_analytics_imports_status",
        ),
        CheckConstraint("source IN ('meta_csv')", name="ck_analytics_imports_source"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    uploaded_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    source: Mapped[str] = mapped_column(
        String(32), default=ImportSource.META_CSV.value, nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    imported_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    column_mapping: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    row_errors: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class VariationMetricSnapshot(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Raw imported ad-performance metrics tied explicitly to a variation/export."""

    __tablename__ = "variation_metric_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "dedupe_key",
            name="uq_metric_snapshots_ws_dedupe",
        ),
        CheckConstraint("spend >= 0", name="ck_metric_snapshots_spend_non_neg"),
        CheckConstraint("impressions >= 0", name="ck_metric_snapshots_impressions_non_neg"),
        CheckConstraint(
            "reach IS NULL OR reach >= 0", name="ck_metric_snapshots_reach_non_neg"
        ),
        CheckConstraint(
            "link_clicks IS NULL OR link_clicks >= 0",
            name="ck_metric_snapshots_link_clicks_non_neg",
        ),
        CheckConstraint(
            "total_clicks IS NULL OR total_clicks >= 0",
            name="ck_metric_snapshots_total_clicks_non_neg",
        ),
        CheckConstraint(
            "video_views IS NULL OR video_views >= 0",
            name="ck_metric_snapshots_video_views_non_neg",
        ),
        CheckConstraint(
            "conversions IS NULL OR conversions >= 0",
            name="ck_metric_snapshots_conversions_non_neg",
        ),
        CheckConstraint(
            "conversion_value IS NULL OR conversion_value >= 0",
            name="ck_metric_snapshots_conv_val_non_neg",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    import_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("analytics_imports.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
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
    export_record_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("export_records.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    # External campaign / ad identity (kept verbatim for auditability)
    external_campaign_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    external_campaign_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    external_ad_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    external_ad_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Reporting window
    reporting_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    reporting_period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)

    # Raw imported metrics (exact Numeric for monetary values; nullable when absent)
    spend: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, nullable=False)
    reach: Mapped[int | None] = mapped_column(Integer, nullable=True)
    link_clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    video_views: Mapped[int | None] = mapped_column(Integer, nullable=True)
    conversions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    conversion_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)

    # Deduplication & provenance
    dedupe_key: Mapped[str] = mapped_column(String(64), nullable=False)
    import_source: Mapped[str] = mapped_column(
        String(32), default=ImportSource.META_CSV.value, nullable=False
    )
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
