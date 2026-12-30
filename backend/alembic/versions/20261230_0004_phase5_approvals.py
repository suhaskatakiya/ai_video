"""Phase 5: approval_queues, approval_items, review_comments, approval_history_events

Revision ID: 20261230_0004
Revises: 20261230_0003
Create Date: 2026-12-30 23:44:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261230_0004"
down_revision: str | None = "20261230_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "approval_queues",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("brand_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "slug", name="uq_approval_queues_ws_slug"),
    )
    op.create_index(
        "ix_approval_queues_workspace_id", "approval_queues", ["workspace_id"], unique=False
    )
    op.create_index("ix_approval_queues_brand_id", "approval_queues", ["brand_id"], unique=False)
    op.create_index("ix_approval_queues_slug", "approval_queues", ["slug"], unique=False)

    op.create_table(
        "approval_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("queue_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("variation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("submitted_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("decided_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("override_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "state", sa.String(length=24), nullable=False, server_default="pending_review"
        ),
        sa.Column("submission_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("latest_feedback", sa.Text(), nullable=True),
        sa.Column(
            "authenticity_checklist",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("override_used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "state IN ('pending_review', 'changes_requested', 'approved', 'rejected')",
            name="ck_approval_items_state",
        ),
        sa.CheckConstraint("submission_count >= 1", name="ck_approval_items_submission_count_pos"),
        sa.ForeignKeyConstraint(["decided_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["override_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["queue_id"], ["approval_queues.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["variation_id"], ["ad_variations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "queue_id", "variation_id", name="uq_approval_items_queue_variation"
        ),
    )
    op.create_index(
        "ix_approval_items_workspace_id", "approval_items", ["workspace_id"], unique=False
    )
    op.create_index("ix_approval_items_queue_id", "approval_items", ["queue_id"], unique=False)
    op.create_index(
        "ix_approval_items_variation_id", "approval_items", ["variation_id"], unique=False
    )
    op.create_index("ix_approval_items_state", "approval_items", ["state"], unique=False)

    op.create_table(
        "review_comments",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("approval_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("author_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("timestamp_seconds", sa.Float(), nullable=True),
        sa.Column("comment_type", sa.String(length=24), nullable=False, server_default="comment"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "comment_type IN ('comment', 'change_request', 'rejection', 'override', 'submission')",
            name="ck_review_comments_type",
        ),
        sa.ForeignKeyConstraint(["approval_item_id"], ["approval_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_review_comments_workspace_id", "review_comments", ["workspace_id"], unique=False
    )
    op.create_index(
        "ix_review_comments_approval_item_id",
        "review_comments",
        ["approval_item_id"],
        unique=False,
    )
    op.create_index(
        "ix_review_comments_created_at", "review_comments", ["created_at"], unique=False
    )

    op.create_table(
        "approval_history_events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("approval_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("from_state", sa.String(length=24), nullable=True),
        sa.Column("to_state", sa.String(length=24), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approval_item_id"], ["approval_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_approval_history_events_workspace_id",
        "approval_history_events",
        ["workspace_id"],
        unique=False,
    )
    op.create_index(
        "ix_approval_history_events_approval_item_id",
        "approval_history_events",
        ["approval_item_id"],
        unique=False,
    )
    op.create_index(
        "ix_approval_history_events_created_at",
        "approval_history_events",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_approval_history_events_created_at", table_name="approval_history_events")
    op.drop_index(
        "ix_approval_history_events_approval_item_id", table_name="approval_history_events"
    )
    op.drop_index("ix_approval_history_events_workspace_id", table_name="approval_history_events")
    op.drop_table("approval_history_events")

    op.drop_index("ix_review_comments_created_at", table_name="review_comments")
    op.drop_index("ix_review_comments_approval_item_id", table_name="review_comments")
    op.drop_index("ix_review_comments_workspace_id", table_name="review_comments")
    op.drop_table("review_comments")

    op.drop_index("ix_approval_items_state", table_name="approval_items")
    op.drop_index("ix_approval_items_variation_id", table_name="approval_items")
    op.drop_index("ix_approval_items_queue_id", table_name="approval_items")
    op.drop_index("ix_approval_items_workspace_id", table_name="approval_items")
    op.drop_table("approval_items")

    op.drop_index("ix_approval_queues_slug", table_name="approval_queues")
    op.drop_index("ix_approval_queues_brand_id", table_name="approval_queues")
    op.drop_index("ix_approval_queues_workspace_id", table_name="approval_queues")
    op.drop_table("approval_queues")
