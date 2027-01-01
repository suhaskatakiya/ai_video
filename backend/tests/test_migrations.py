"""Alembic migration round-trip test against real PostgreSQL."""

from pathlib import Path

from alembic.config import Config
from sqlalchemy import inspect

from alembic import command
from app.db.session import get_engine, reset_db_caches


def test_alembic_upgrade_downgrade_upgrade_cycle() -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    # Downgrade cleanly to empty schema, then upgrade back to head
    command.downgrade(alembic_cfg, "base")
    reset_db_caches()
    empty_tables = set(inspect(get_engine()).get_table_names())
    assert "users" not in empty_tables
    assert "workspaces" not in empty_tables

    command.upgrade(alembic_cfg, "head")
    reset_db_caches()
    inspector = inspect(get_engine())
    tables = set(inspector.get_table_names())
    assert {
        "users",
        "workspaces",
        "workspace_members",
        "refresh_tokens",
        "brands",
        "products",
        "media_assets",
        "creative_briefs",
        "ai_generation_runs",
        "ad_variations",
        "approval_queues",
        "approval_items",
        "review_comments",
        "approval_history_events",
        "render_jobs",
        "export_records",
        "usage_ledger_entries",
        "billing_customers",
        "subscriptions",
        "stripe_webhook_events",
        "analytics_imports",
        "variation_metric_snapshots",
        "pilot_feedback",
    }.issubset(tables)

    # Verify key unique constraints / indexes exist on PostgreSQL
    user_indexes = {idx["name"] for idx in inspector.get_indexes("users")}
    assert "ix_users_email" in user_indexes

    token_indexes = {idx["name"] for idx in inspector.get_indexes("refresh_tokens")}
    assert "ix_refresh_tokens_token_hash" in token_indexes
    assert "ix_refresh_tokens_family_id" in token_indexes
