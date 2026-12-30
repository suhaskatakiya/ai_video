"""SQLAlchemy ORM models for CreativeBrief, AIGenerationRun, and AdVariation."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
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

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.modules.assets.models import MediaAsset
    from app.modules.brands.models import Brand
    from app.modules.products.models import Product


class CreativePlatform(StrEnum):
    """Target placement platform for creative variation generation."""

    INSTAGRAM_REELS = "instagram_reels"
    TIKTOK = "tiktok"
    YOUTUBE_SHORTS = "youtube_shorts"
    META_FEED = "meta_feed"
    PINTEREST = "pinterest"
    YOUTUBE_LANDSCAPE = "youtube_landscape"


class BriefStatus(StrEnum):
    """Lifecycle states of a creative brief."""

    DRAFT = "draft"
    GENERATED = "generated"
    NEEDS_REVIEW = "needs_review"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    ARCHIVED = "archived"


class GenerationRunStatus(StrEnum):
    """Execution states of an AI generation audit record."""

    RUNNING = "running"
    COMPLETED = "completed"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    FAILED = "failed"


class VariationValidationStatus(StrEnum):
    """Deterministic claim validation status for a generated variation."""

    PASSED = "passed"
    WARNINGS = "warnings"
    BLOCKED = "blocked"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class CreativeBrief(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Merchant creative brief grounding 3 authentic ad opening variations."""

    __tablename__ = "creative_briefs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'generated', 'needs_review', "
            "'insufficient_evidence', 'archived')",
            name="ck_creative_briefs_status",
        ),
        CheckConstraint(
            "platform IN ('instagram_reels', 'tiktok', 'youtube_shorts', "
            "'meta_feed', 'pinterest', 'youtube_landscape')",
            name="ck_creative_briefs_platform",
        ),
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
    source_demo_asset_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_assets.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    campaign_objective: Mapped[str] = mapped_column(String(120), nullable=False)
    target_audience: Mapped[str | None] = mapped_column(Text, nullable=True)
    platform: Mapped[str] = mapped_column(
        String(40), default=CreativePlatform.INSTAGRAM_REELS.value, nullable=False
    )
    tone: Mapped[str | None] = mapped_column(String(120), nullable=True)
    creative_angle: Mapped[str | None] = mapped_column(String(200), nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default=BriefStatus.DRAFT.value, index=True, nullable=False
    )
    billing_period_month: Mapped[str] = mapped_column(String(7), index=True, nullable=False)

    brand: Mapped[Brand] = relationship(foreign_keys=[brand_id])
    product: Mapped[Product] = relationship(foreign_keys=[product_id])
    source_demo_asset: Mapped[MediaAsset | None] = relationship(foreign_keys=[source_demo_asset_id])
    generation_runs: Mapped[list[AIGenerationRun]] = relationship(
        back_populates="brief",
        cascade="all, delete-orphan",
        order_by="AIGenerationRun.run_number.desc()",
    )
    variations: Mapped[list[AdVariation]] = relationship(
        back_populates="brief",
        cascade="all, delete-orphan",
        order_by="AdVariation.variation_index.asc()",
    )


class AIGenerationRun(UUIDPrimaryKeyMixin, Base):
    """Immutable audit record of every AI generation attempt for a creative brief."""

    __tablename__ = "ai_generation_runs"
    __table_args__ = (
        UniqueConstraint("brief_id", "run_number", name="uq_generation_runs_brief_number"),
        CheckConstraint(
            "status IN ('running', 'completed', 'insufficient_evidence', 'failed')",
            name="ck_ai_generation_runs_status",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    brief_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("creative_briefs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    triggered_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    run_number: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=GenerationRunStatus.RUNNING.value, index=True, nullable=False
    )
    grounding_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    prompt_injection_flags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    raw_output: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    validation_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    insufficient_evidence: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_usage: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    brief: Mapped[CreativeBrief] = relationship(back_populates="generation_runs")
    variations: Mapped[list[AdVariation]] = relationship(
        back_populates="generation_run",
        cascade="all, delete-orphan",
        order_by="AdVariation.variation_index.asc()",
    )


class AdVariation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured opening hook, caption sequence, and CTA variation with validation outcome."""

    __tablename__ = "ad_variations"
    __table_args__ = (
        UniqueConstraint("generation_run_id", "variation_index", name="uq_ad_variations_run_index"),
        CheckConstraint(
            "validation_status IN ('passed', 'warnings', 'blocked', 'insufficient_evidence')",
            name="ck_ad_variations_validation_status",
        ),
        CheckConstraint(
            "variation_index >= 1 AND variation_index <= 10",
            name="ck_ad_variations_index_range",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    brief_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("creative_briefs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    generation_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_generation_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    variation_index: Mapped[int] = mapped_column(Integer, nullable=False)
    opening_hook: Mapped[str] = mapped_column(Text, nullable=False)
    caption_sequence: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    cta: Mapped[str] = mapped_column(Text, nullable=False)
    creative_angle: Mapped[str] = mapped_column(String(200), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    claims_used: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    validation_status: Mapped[str] = mapped_column(
        String(24), default=VariationValidationStatus.PASSED.value, index=True, nullable=False
    )
    validation_issues: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    brief: Mapped[CreativeBrief] = relationship(back_populates="variations")
    generation_run: Mapped[AIGenerationRun] = relationship(back_populates="variations")
