"""Phase 6: render_jobs, export_records, usage_ledger_entries + exported_video media type

Revision ID: 20261230_0005
Revises: 20261230_0004
Create Date: 2026-12-30 23:55:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261230_0005"
down_revision: str | None = "20261230_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Allow exported_video inside media_assets without modifying existing rows.
    op.drop_constraint("ck_media_assets_media_type", "media_assets", type_="check")
    op.create_check_constraint(
        "ck_media_assets_media_type",
        "media_assets",
        "media_type IN ('product_demo_video', 'product_packshot_image', "
        "'brand_logo', 'supporting_asset', 'exported_video')",
    )

    op.create_table(
        "render_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("brand_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("creative_brief_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("variation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("approval_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_media_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("output_media_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("requested_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="queued"),
        sa.Column("aspect_ratio", sa.String(length=8), nullable=False),
        sa.Column("render_manifest", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_checksum", sa.String(length=64), nullable=False),
        sa.Column("output_checksum", sa.String(length=64), nullable=True),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("worker_id", sa.String(length=120), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("billing_period_month", sa.String(length=7), nullable=False),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'processing', 'completed', 'failed', 'cancelled')",
            name="ck_render_jobs_status",
        ),
        sa.CheckConstraint(
            "aspect_ratio IN ('9:16', '4:5', '1:1', '16:9')",
            name="ck_render_jobs_aspect_ratio",
        ),
        sa.CheckConstraint(
            "progress >= 0 AND progress <= 100",
            name="ck_render_jobs_progress_range",
        ),
        sa.ForeignKeyConstraint(["approval_item_id"], ["approval_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["creative_brief_id"], ["creative_briefs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["output_media_id"], ["media_assets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_media_id"], ["media_assets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["variation_id"], ["ad_variations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workspace_id",
            "idempotency_key",
            name="uq_render_jobs_ws_idempotency",
        ),
    )
    op.create_index("ix_render_jobs_workspace_id", "render_jobs", ["workspace_id"], unique=False)
    op.create_index("ix_render_jobs_brand_id", "render_jobs", ["brand_id"], unique=False)
    op.create_index("ix_render_jobs_product_id", "render_jobs", ["product_id"], unique=False)
    op.create_index(
        "ix_render_jobs_creative_brief_id", "render_jobs", ["creative_brief_id"], unique=False
    )
    op.create_index("ix_render_jobs_variation_id", "render_jobs", ["variation_id"], unique=False)
    op.create_index(
        "ix_render_jobs_approval_item_id", "render_jobs", ["approval_item_id"], unique=False
    )
    op.create_index(
        "ix_render_jobs_source_media_id", "render_jobs", ["source_media_id"], unique=False
    )
    op.create_index(
        "ix_render_jobs_output_media_id", "render_jobs", ["output_media_id"], unique=False
    )
    op.create_index("ix_render_jobs_status", "render_jobs", ["status"], unique=False)
    op.create_index(
        "ix_render_jobs_billing_period_month",
        "render_jobs",
        ["billing_period_month"],
        unique=False,
    )

    op.create_table(
        "export_records",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("brand_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("creative_brief_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("variation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("approval_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_media_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("render_job_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("output_media_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("export_format", sa.String(length=16), nullable=False, server_default="mp4"),
        sa.Column("aspect_ratio", sa.String(length=8), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("duration_seconds", sa.Float(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("billing_period_month", sa.String(length=7), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "aspect_ratio IN ('9:16', '4:5', '1:1', '16:9')",
            name="ck_export_records_aspect_ratio",
        ),
        sa.CheckConstraint("file_size > 0", name="ck_export_records_file_size_pos"),
        sa.CheckConstraint("duration_seconds > 0", name="ck_export_records_duration_pos"),
        sa.ForeignKeyConstraint(["approval_item_id"], ["approval_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["creative_brief_id"], ["creative_briefs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["output_media_id"], ["media_assets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["render_job_id"], ["render_jobs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["source_media_id"], ["media_assets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["variation_id"], ["ad_variations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("render_job_id", name="uq_export_records_render_job_id"),
    )
    op.create_index(
        "ix_export_records_workspace_id", "export_records", ["workspace_id"], unique=False
    )
    op.create_index("ix_export_records_brand_id", "export_records", ["brand_id"], unique=False)
    op.create_index("ix_export_records_product_id", "export_records", ["product_id"], unique=False)
    op.create_index(
        "ix_export_records_creative_brief_id",
        "export_records",
        ["creative_brief_id"],
        unique=False,
    )
    op.create_index(
        "ix_export_records_variation_id", "export_records", ["variation_id"], unique=False
    )
    op.create_index(
        "ix_export_records_approval_item_id",
        "export_records",
        ["approval_item_id"],
        unique=False,
    )
    op.create_index(
        "ix_export_records_render_job_id", "export_records", ["render_job_id"], unique=True
    )
    op.create_index(
        "ix_export_records_output_media_id", "export_records", ["output_media_id"], unique=False
    )
    op.create_index(
        "ix_export_records_sha256_checksum", "export_records", ["sha256_checksum"], unique=False
    )
    op.create_index(
        "ix_export_records_billing_period_month",
        "export_records",
        ["billing_period_month"],
        unique=False,
    )
    op.create_index("ix_export_records_created_at", "export_records", ["created_at"], unique=False)

    op.create_table(
        "usage_ledger_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("subscription_plan", sa.String(length=32), nullable=False),
        sa.Column("usage_type", sa.String(length=40), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("render_job_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("export_record_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("billing_period_month", sa.String(length=7), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "usage_type IN ('captioned_export_reserved', "
            "'captioned_export_released', 'captioned_export_committed')",
            name="ck_usage_ledger_type",
        ),
        sa.ForeignKeyConstraint(["export_record_id"], ["export_records.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["render_job_id"], ["render_jobs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_usage_ledger_entries_workspace_id",
        "usage_ledger_entries",
        ["workspace_id"],
        unique=False,
    )
    op.create_index(
        "ix_usage_ledger_entries_usage_type", "usage_ledger_entries", ["usage_type"], unique=False
    )
    op.create_index(
        "ix_usage_ledger_entries_render_job_id",
        "usage_ledger_entries",
        ["render_job_id"],
        unique=False,
    )
    op.create_index(
        "ix_usage_ledger_entries_billing_period_month",
        "usage_ledger_entries",
        ["billing_period_month"],
        unique=False,
    )
    op.create_index(
        "ix_usage_ledger_entries_created_at", "usage_ledger_entries", ["created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_usage_ledger_entries_created_at", table_name="usage_ledger_entries")
    op.drop_index("ix_usage_ledger_entries_billing_period_month", table_name="usage_ledger_entries")
    op.drop_index("ix_usage_ledger_entries_render_job_id", table_name="usage_ledger_entries")
    op.drop_index("ix_usage_ledger_entries_usage_type", table_name="usage_ledger_entries")
    op.drop_index("ix_usage_ledger_entries_workspace_id", table_name="usage_ledger_entries")
    op.drop_table("usage_ledger_entries")

    op.drop_index("ix_export_records_created_at", table_name="export_records")
    op.drop_index("ix_export_records_billing_period_month", table_name="export_records")
    op.drop_index("ix_export_records_sha256_checksum", table_name="export_records")
    op.drop_index("ix_export_records_output_media_id", table_name="export_records")
    op.drop_index("ix_export_records_render_job_id", table_name="export_records")
    op.drop_index("ix_export_records_approval_item_id", table_name="export_records")
    op.drop_index("ix_export_records_variation_id", table_name="export_records")
    op.drop_index("ix_export_records_creative_brief_id", table_name="export_records")
    op.drop_index("ix_export_records_product_id", table_name="export_records")
    op.drop_index("ix_export_records_brand_id", table_name="export_records")
    op.drop_index("ix_export_records_workspace_id", table_name="export_records")
    op.drop_table("export_records")

    op.drop_index("ix_render_jobs_billing_period_month", table_name="render_jobs")
    op.drop_index("ix_render_jobs_status", table_name="render_jobs")
    op.drop_index("ix_render_jobs_output_media_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_source_media_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_approval_item_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_variation_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_creative_brief_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_product_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_brand_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_workspace_id", table_name="render_jobs")
    op.drop_table("render_jobs")

    op.drop_constraint("ck_media_assets_media_type", "media_assets", type_="check")
    op.create_check_constraint(
        "ck_media_assets_media_type",
        "media_assets",
        "media_type IN ('product_demo_video', 'product_packshot_image', "
        "'brand_logo', 'supporting_asset')",
    )
