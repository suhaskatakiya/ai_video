"""Phase 9: add export_records.first_downloaded_at and pilot_feedback table.

Revision ID: 20270101_0007
Revises: 20261231_0006
Create Date: 2027-01-01 00:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20270101_0007"
down_revision: str | None = "20261231_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "export_records",
        sa.Column("first_downloaded_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "pilot_feedback",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("submitted_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("product_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("creative_brief_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("export_record_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "category IN ('onboarding', 'creative_quality', 'generated_hooks', "
            "'caption_accuracy', 'video_rendering', 'export_experience', 'overall_usefulness')",
            name="ck_pilot_feedback_category",
        ),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_pilot_feedback_rating_range"),
        sa.ForeignKeyConstraint(["creative_brief_id"], ["creative_briefs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["export_record_id"], ["export_records.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_pilot_feedback_workspace_id", "pilot_feedback", ["workspace_id"], unique=False
    )
    op.create_index("ix_pilot_feedback_category", "pilot_feedback", ["category"], unique=False)


def downgrade() -> None:
    op.drop_table("pilot_feedback")
    op.drop_column("export_records", "first_downloaded_at")
