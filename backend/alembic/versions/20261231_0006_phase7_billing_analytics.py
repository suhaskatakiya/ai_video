"""Phase 7: billing_customers, subscriptions, stripe_webhook_events, analytics tables.

Revision ID: 20261231_0006
Revises: 20261230_0005
Create Date: 2026-12-31 00:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261231_0006"
down_revision: str | None = "20261230_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "billing_customers",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("stripe_customer_id", sa.String(length=120), nullable=False),
        sa.Column("billing_email", sa.String(length=320), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", name="uq_billing_customers_workspace_id"),
        sa.UniqueConstraint("stripe_customer_id", name="uq_billing_customers_stripe_customer_id"),
    )
    op.create_index(
        "ix_billing_customers_workspace_id", "billing_customers", ["workspace_id"], unique=True
    )
    op.create_index(
        "ix_billing_customers_stripe_customer_id",
        "billing_customers",
        ["stripe_customer_id"],
        unique=True,
    )

    op.create_table(
        "subscriptions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("billing_customer_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("stripe_customer_id", sa.String(length=120), nullable=False),
        sa.Column("stripe_subscription_id", sa.String(length=120), nullable=False),
        sa.Column("stripe_price_id", sa.String(length=120), nullable=True),
        sa.Column("plan_code", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("billing_interval", sa.String(length=16), nullable=True),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False),
        sa.Column("canceled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_event_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_event_id", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("plan_code IN ('starter', 'agency')", name="ck_subscriptions_plan_code"),
        sa.CheckConstraint(
            "status IN ('incomplete', 'incomplete_expired', 'trialing', 'active', "
            "'past_due', 'canceled', 'unpaid', 'paused')",
            name="ck_subscriptions_status",
        ),
        sa.CheckConstraint(
            "billing_interval IS NULL OR billing_interval IN ('month', 'year')",
            name="ck_subscriptions_interval",
        ),
        sa.ForeignKeyConstraint(
            ["billing_customer_id"], ["billing_customers.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", name="uq_subscriptions_workspace_id"),
        sa.UniqueConstraint(
            "stripe_subscription_id", name="uq_subscriptions_stripe_subscription_id"
        ),
    )
    op.create_index("ix_subscriptions_workspace_id", "subscriptions", ["workspace_id"], unique=True)
    op.create_index(
        "ix_subscriptions_stripe_customer_id",
        "subscriptions",
        ["stripe_customer_id"],
        unique=False,
    )
    op.create_index(
        "ix_subscriptions_stripe_subscription_id",
        "subscriptions",
        ["stripe_subscription_id"],
        unique=True,
    )

    op.create_table(
        "stripe_webhook_events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("stripe_event_id", sa.String(length=120), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("event_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_status", sa.String(length=24), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "processing_status IN ('processed', 'ignored', 'failed')",
            name="ck_stripe_webhook_events_status",
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stripe_event_id", name="uq_stripe_webhook_events_stripe_event_id"),
    )
    op.create_index(
        "ix_stripe_webhook_events_stripe_event_id",
        "stripe_webhook_events",
        ["stripe_event_id"],
        unique=True,
    )
    op.create_index(
        "ix_stripe_webhook_events_event_type", "stripe_webhook_events", ["event_type"], unique=False
    )
    op.create_index(
        "ix_stripe_webhook_events_workspace_id",
        "stripe_webhook_events",
        ["workspace_id"],
        unique=False,
    )

    op.create_table(
        "analytics_imports",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("imported_rows", sa.Integer(), nullable=False),
        sa.Column("updated_rows", sa.Integer(), nullable=False),
        sa.Column("skipped_rows", sa.Integer(), nullable=False),
        sa.Column("error_rows", sa.Integer(), nullable=False),
        sa.Column("column_mapping", sa.JSON(), nullable=False),
        sa.Column("row_errors", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('completed', 'completed_with_errors', 'failed')",
            name="ck_analytics_imports_status",
        ),
        sa.CheckConstraint("source IN ('meta_csv')", name="ck_analytics_imports_source"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_analytics_imports_workspace_id", "analytics_imports", ["workspace_id"], unique=False
    )
    op.create_index(
        "ix_analytics_imports_file_sha256", "analytics_imports", ["file_sha256"], unique=False
    )

    op.create_table(
        "variation_metric_snapshots",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("import_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("brand_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("creative_brief_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("variation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("export_record_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("external_campaign_id", sa.String(length=120), nullable=True),
        sa.Column("external_campaign_name", sa.String(length=255), nullable=True),
        sa.Column("external_ad_id", sa.String(length=120), nullable=True),
        sa.Column("external_ad_name", sa.String(length=255), nullable=True),
        sa.Column("reporting_date", sa.Date(), nullable=False),
        sa.Column("reporting_period_end", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("spend", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=False),
        sa.Column("reach", sa.Integer(), nullable=True),
        sa.Column("link_clicks", sa.Integer(), nullable=True),
        sa.Column("total_clicks", sa.Integer(), nullable=True),
        sa.Column("video_views", sa.Integer(), nullable=True),
        sa.Column("conversions", sa.Integer(), nullable=True),
        sa.Column("conversion_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("dedupe_key", sa.String(length=64), nullable=False),
        sa.Column("import_source", sa.String(length=32), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("spend >= 0", name="ck_metric_snapshots_spend_non_neg"),
        sa.CheckConstraint("impressions >= 0", name="ck_metric_snapshots_impressions_non_neg"),
        sa.CheckConstraint(
            "reach IS NULL OR reach >= 0", name="ck_metric_snapshots_reach_non_neg"
        ),
        sa.CheckConstraint(
            "link_clicks IS NULL OR link_clicks >= 0",
            name="ck_metric_snapshots_link_clicks_non_neg",
        ),
        sa.CheckConstraint(
            "total_clicks IS NULL OR total_clicks >= 0",
            name="ck_metric_snapshots_total_clicks_non_neg",
        ),
        sa.CheckConstraint(
            "video_views IS NULL OR video_views >= 0",
            name="ck_metric_snapshots_video_views_non_neg",
        ),
        sa.CheckConstraint(
            "conversions IS NULL OR conversions >= 0",
            name="ck_metric_snapshots_conversions_non_neg",
        ),
        sa.CheckConstraint(
            "conversion_value IS NULL OR conversion_value >= 0",
            name="ck_metric_snapshots_conv_val_non_neg",
        ),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["creative_brief_id"], ["creative_briefs.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["export_record_id"], ["export_records.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["import_id"], ["analytics_imports.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["variation_id"], ["ad_variations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workspace_id", "dedupe_key", name="uq_metric_snapshots_ws_dedupe"
        ),
    )
    op.create_index(
        "ix_variation_metric_snapshots_workspace_id",
        "variation_metric_snapshots",
        ["workspace_id"],
        unique=False,
    )
    op.create_index(
        "ix_variation_metric_snapshots_import_id",
        "variation_metric_snapshots",
        ["import_id"],
        unique=False,
    )
    op.create_index(
        "ix_variation_metric_snapshots_brand_id",
        "variation_metric_snapshots",
        ["brand_id"],
        unique=False,
    )
    op.create_index(
        "ix_variation_metric_snapshots_product_id",
        "variation_metric_snapshots",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        "ix_variation_metric_snapshots_creative_brief_id",
        "variation_metric_snapshots",
        ["creative_brief_id"],
        unique=False,
    )
    op.create_index(
        "ix_variation_metric_snapshots_variation_id",
        "variation_metric_snapshots",
        ["variation_id"],
        unique=False,
    )
    op.create_index(
        "ix_variation_metric_snapshots_export_record_id",
        "variation_metric_snapshots",
        ["export_record_id"],
        unique=False,
    )
    op.create_index(
        "ix_variation_metric_snapshots_reporting_date",
        "variation_metric_snapshots",
        ["reporting_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("variation_metric_snapshots")
    op.drop_table("analytics_imports")
    op.drop_table("stripe_webhook_events")
    op.drop_table("subscriptions")
    op.drop_table("billing_customers")
