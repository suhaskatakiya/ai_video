# FrameTest AI — Database Design

> **Phase 7 Status:** All migrations `20261229_0001` through `20261231_0006` (including `billing_customers`, `subscriptions`, `stripe_webhook_events`, `analytics_imports`, and `variation_metric_snapshots`) are implemented in SQLAlchemy 2.0 and verified on PostgreSQL 17.4.

## 1. Multi-Tenancy Strategy

- **Engine:** PostgreSQL 17 (SQLAlchemy 2.0 + `psycopg` v3 driver + connection pooling).
- **No SQLite substitution:** `get_engine()` explicitly rejects non-PostgreSQL `DATABASE_URL` values.
- **Primary Keys:** Native PostgreSQL `UUID` (`sqlalchemy.Uuid(as_uuid=True)`).
- **Audit Fields:** `TIMESTAMP WITH TIME ZONE` stored in UTC.
- **Pattern:** Shared schema with mandatory `workspace_id` foreign keys and membership verification on every tenant-scoped endpoint.

---

## 2. Implemented Phase 2 Schema (`20261229_0001`)

```mermaid
erDiagram
    USERS ||--o{ WORKSPACES : "owns (RESTRICT)"
    USERS ||--o{ WORKSPACE_MEMBERS : "belongs to (CASCADE)"
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : "has (CASCADE)"
    USERS ||--o{ REFRESH_TOKENS : "sessions (CASCADE)"
```

### `users`
- `id` `UUID` PK
- `email` `VARCHAR(320)` NOT NULL, UNIQUE, indexed (`ix_users_email`) — normalized lowercase
- `full_name` `VARCHAR(150)` NOT NULL
- `password_hash` `VARCHAR(255)` NOT NULL (Argon2id PHC string)
- `is_active` `BOOLEAN` NOT NULL DEFAULT `true`
- `email_verified` `BOOLEAN` NOT NULL DEFAULT `false`
- `created_at`, `updated_at` `TIMESTAMPTZ` NOT NULL

### `workspaces`
- `id` `UUID` PK
- `name` `VARCHAR(120)` NOT NULL
- `slug` `VARCHAR(140)` NOT NULL, UNIQUE, indexed (`ix_workspaces_slug`)
- `owner_id` `UUID` NOT NULL FK → `users.id` (`ON DELETE RESTRICT`), indexed (`ix_workspaces_owner_id`)
- `plan` `VARCHAR(32)` NOT NULL DEFAULT `'starter'` — `CHECK (plan IN ('starter', 'agency'))`
- `status` `VARCHAR(32)` NOT NULL DEFAULT `'active'` — `CHECK (status IN ('active', 'suspended', 'archived'))`
- `created_at`, `updated_at` `TIMESTAMPTZ` NOT NULL

### `workspace_members`
- `id` `UUID` PK
- `workspace_id` `UUID` NOT NULL FK → `workspaces.id` (`ON DELETE CASCADE`), indexed
- `user_id` `UUID` NOT NULL FK → `users.id` (`ON DELETE CASCADE`), indexed
- `role` `VARCHAR(20)` NOT NULL — `CHECK (role IN ('OWNER', 'ADMIN', 'EDITOR', 'VIEWER'))`
- `joined_at` `TIMESTAMPTZ` NOT NULL
- Unique constraint: `uq_workspace_members_workspace_user (workspace_id, user_id)`

### `refresh_tokens`
- `id` `UUID` PK
- `user_id` `UUID` NOT NULL FK → `users.id` (`ON DELETE CASCADE`), indexed
- `token_hash` `VARCHAR(64)` NOT NULL, UNIQUE, indexed (SHA-256 hex digest; raw token never stored)
- `family_id` `UUID` NOT NULL, indexed (rotation family tracking & reuse revocation)
- `expires_at` `TIMESTAMPTZ` NOT NULL, indexed
- `revoked_at` `TIMESTAMPTZ` NULL
- `created_at` `TIMESTAMPTZ` NOT NULL

---

## 3. Phase 6 Rendering & Export Tables (`20261230_0005`)

- **`media_assets` constraint update:** `ck_media_assets_media_type` extended to permit `'exported_video'`.
- **`render_jobs`:** Immutable `render_manifest` JSON snapshot, `status` (`queued`, `processing`, `completed`, `failed`, `cancelled`), `aspect_ratio`, `source_checksum`, `output_checksum`, `progress`, `worker_id`, `locked_at`, `attempts`, `max_attempts`, `idempotency_key`, `billing_period_month`, sanitized `error_code`/`error_message`, FK links to workspace, brand, product, brief, variation, approval item, source media, and output media.
- **`export_records`:** Completed MP4 delivery records linking `render_job_id` (unique) and `output_media_id` with `export_format`, `aspect_ratio`, `width`, `height`, `file_size`, `duration_seconds`, `sha256_checksum`, and `billing_period_month`.
- **`usage_ledger_entries`:** Append-only double-entry export quota ledger (`captioned_export_reserved = +1`, `captioned_export_committed = 0`, `captioned_export_released = -1`) indexed by `(workspace_id, billing_period_month)`.

## 4. Phase 7 Billing & Analytics Tables (`20261231_0006`)

- **`billing_customers`:** Unique 1:1 mapping of `workspace_id` → `stripe_customer_id`.
- **`subscriptions`:** Authoritative Stripe subscription state (`plan_code`, `status`, `billing_interval`, billing period timestamps, `cancel_at_period_end`, `last_event_created_at`, `last_event_id`).
- **`stripe_webhook_events`:** Unique `stripe_event_id` idempotency table recording `event_type`, `processing_status`, `workspace_id`, and summary.
- **`analytics_imports`:** Audit log of Meta Ads Manager CSV uploads (`file_sha256`, `currency`, `status`, row counts, `column_mapping`, `row_errors`).
- **`variation_metric_snapshots`:** Raw imported metrics (`Numeric(14,4)` spend/conversion_value, nullable optional ints) linked to workspace, brand, product, brief, variation, and optional export with unique `(workspace_id, dedupe_key)`.

---

## 5. Connection Pooling Configuration

Configured in `backend/app/core/config.py` and applied in `backend/app/db/session.py`:
- `pool_pre_ping=True`
- `DB_POOL_SIZE` (default `10`)
- `DB_MAX_OVERFLOW` (default `20`)
- `DB_POOL_TIMEOUT` (default `30s`)
- `DB_POOL_RECYCLE` (default `1800s`)
