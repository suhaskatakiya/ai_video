"""Phase 4: creative_briefs, ai_generation_runs, ad_variations

Revision ID: 20261230_0003
Revises: 20261229_0002
Create Date: 2026-12-30 23:32:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261230_0003"
down_revision: str | None = "20261229_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "creative_briefs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("brand_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_demo_asset_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("campaign_objective", sa.String(length=120), nullable=False),
        sa.Column("target_audience", sa.Text(), nullable=True),
        sa.Column(
            "platform", sa.String(length=40), nullable=False, server_default="instagram_reels"
        ),
        sa.Column("tone", sa.String(length=120), nullable=True),
        sa.Column("creative_angle", sa.String(length=200), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="draft"),
        sa.Column("billing_period_month", sa.String(length=7), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'generated', 'needs_review', "
            "'insufficient_evidence', 'archived')",
            name="ck_creative_briefs_status",
        ),
        sa.CheckConstraint(
            "platform IN ('instagram_reels', 'tiktok', 'youtube_shorts', "
            "'meta_feed', 'pinterest', 'youtube_landscape')",
            name="ck_creative_briefs_platform",
        ),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["source_demo_asset_id"], ["media_assets.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_creative_briefs_workspace_id", "creative_briefs", ["workspace_id"], unique=False
    )
    op.create_index("ix_creative_briefs_brand_id", "creative_briefs", ["brand_id"], unique=False)
    op.create_index(
        "ix_creative_briefs_product_id", "creative_briefs", ["product_id"], unique=False
    )
    op.create_index(
        "ix_creative_briefs_source_demo_asset_id",
        "creative_briefs",
        ["source_demo_asset_id"],
        unique=False,
    )
    op.create_index("ix_creative_briefs_status", "creative_briefs", ["status"], unique=False)
    op.create_index(
        "ix_creative_briefs_billing_period_month",
        "creative_briefs",
        ["billing_period_month"],
        unique=False,
    )

    op.create_table(
        "ai_generation_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("brief_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("triggered_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("run_number", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="running"),
        sa.Column(
            "grounding_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "prompt_injection_flags",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("raw_output", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("validation_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "insufficient_evidence", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("token_usage", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('running', 'completed', 'insufficient_evidence', 'failed')",
            name="ck_ai_generation_runs_status",
        ),
        sa.ForeignKeyConstraint(["brief_id"], ["creative_briefs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("brief_id", "run_number", name="uq_generation_runs_brief_number"),
    )
    op.create_index(
        "ix_ai_generation_runs_workspace_id", "ai_generation_runs", ["workspace_id"], unique=False
    )
    op.create_index(
        "ix_ai_generation_runs_brief_id", "ai_generation_runs", ["brief_id"], unique=False
    )
    op.create_index(
        "ix_ai_generation_runs_status", "ai_generation_runs", ["status"], unique=False
    )

    op.create_table(
        "ad_variations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("brief_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("generation_run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("variation_index", sa.Integer(), nullable=False),
        sa.Column("opening_hook", sa.Text(), nullable=False),
        sa.Column(
            "caption_sequence",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("cta", sa.Text(), nullable=False),
        sa.Column("creative_angle", sa.String(length=200), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column(
            "claims_used",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "validation_status", sa.String(length=24), nullable=False, server_default="passed"
        ),
        sa.Column(
            "validation_issues",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "validation_status IN ('passed', 'warnings', 'blocked', 'insufficient_evidence')",
            name="ck_ad_variations_validation_status",
        ),
        sa.CheckConstraint(
            "variation_index >= 1 AND variation_index <= 10",
            name="ck_ad_variations_index_range",
        ),
        sa.ForeignKeyConstraint(["brief_id"], ["creative_briefs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["generation_run_id"], ["ai_generation_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "generation_run_id", "variation_index", name="uq_ad_variations_run_index"
        ),
    )
    op.create_index(
        "ix_ad_variations_workspace_id", "ad_variations", ["workspace_id"], unique=False
    )
    op.create_index("ix_ad_variations_brief_id", "ad_variations", ["brief_id"], unique=False)
    op.create_index(
        "ix_ad_variations_generation_run_id", "ad_variations", ["generation_run_id"], unique=False
    )
    op.create_index(
        "ix_ad_variations_validation_status", "ad_variations", ["validation_status"], unique=False
    )
    op.create_index("ix_ad_variations_is_active", "ad_variations", ["is_active"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ad_variations_is_active", table_name="ad_variations")
    op.drop_index("ix_ad_variations_validation_status", table_name="ad_variations")
    op.drop_index("ix_ad_variations_generation_run_id", table_name="ad_variations")
    op.drop_index("ix_ad_variations_brief_id", table_name="ad_variations")
    op.drop_index("ix_ad_variations_workspace_id", table_name="ad_variations")
    op.drop_table("ad_variations")

    op.drop_index("ix_ai_generation_runs_status", table_name="ai_generation_runs")
    op.drop_index("ix_ai_generation_runs_brief_id", table_name="ai_generation_runs")
    op.drop_index("ix_ai_generation_runs_workspace_id", table_name="ai_generation_runs")
    op.drop_table("ai_generation_runs")

    op.drop_index("ix_creative_briefs_billing_period_month", table_name="creative_briefs")
    op.drop_index("ix_creative_briefs_status", table_name="creative_briefs")
    op.drop_index("ix_creative_briefs_source_demo_asset_id", table_name="creative_briefs")
    op.drop_index("ix_creative_briefs_product_id", table_name="creative_briefs")
    op.drop_index("ix_creative_briefs_brand_id", table_name="creative_briefs")
    op.drop_index("ix_creative_briefs_workspace_id", table_name="creative_briefs")
    op.drop_table("creative_briefs")
