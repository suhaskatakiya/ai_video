# FrameTest AI — Database Design

> **Phase 5 Status:** Migrations `20261229_0001` (auth/workspaces), `20261229_0002` (brands/products/media), `20261230_0003` (creative briefs/runs/variations), AND `20261230_0004` (`approval_queues`, `approval_items`, `review_comments`, `approval_history_events`) are implemented in SQLAlchemy 2.0 and verified on PostgreSQL 17.4. Remaining tables are planned for Phases 6–7.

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

## 3. Planned Domain Tables (Phases 3–7)

- **Phase 3 (Brand, Catalog & Media):** `brands`, `products`, `media_assets`
- **Phase 4 (AI Creative):** `creative_briefs`, `ai_generation_runs`, `ad_variations`
- **Phase 5 (Approvals):** `approval_queues` (1 Starter / 5 Agency), `approval_items`, `review_comments`
- **Phase 6 (Rendering & Exports):** `render_jobs`, `export_records`, `usage_ledger_entries`
- **Phase 7 (Billing & Analytics):** `plans`, `subscriptions`, `variation_metric_snapshots`

---

## 4. Connection Pooling Configuration

Configured in `backend/app/core/config.py` and applied in `backend/app/db/session.py`:
- `pool_pre_ping=True`
- `DB_POOL_SIZE` (default `10`)
- `DB_MAX_OVERFLOW` (default `20`)
- `DB_POOL_TIMEOUT` (default `30s`)
- `DB_POOL_RECYCLE` (default `1800s`)
