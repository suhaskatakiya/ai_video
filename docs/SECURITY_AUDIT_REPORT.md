# FrameTest AI — Security Audit Report (Phase 8)

> **Scope Disclaimer:** This is an internal engineering code & configuration audit performed autonomously across Phases 1–8. It is **not** a formal third-party penetration test or security certification (e.g., SOC 2, ISO 27001).

## 1. Authentication & Session Controls (Verified)

| Control | Implementation | Status |
| --- | --- | --- |
| Password hashing | Argon2id (`argon2-cffi`) with minimum strength policy; never echoed in validation errors | Verified |
| Access tokens | Short-lived JWT (15 min) via `HttpOnly` cookie or `Bearer` token | Verified |
| Refresh tokens | SHA-256 hashed in `refresh_tokens`, family rotation + reuse revocation | Verified |
| CSRF protection | Double-submit `ft_csrf_token` cookie matched against `X-CSRF-Token` header on cookie mutations | Verified |
| Rate limiting | Sliding-window limiter on `/register`, `/login`, `/refresh` (in-memory; see residual risk) | Verified (single-node) |
| Endpoint auth sweep | Automated AST scan of **all 87 FastAPI routes** — every business route requires `get_current_user` / `get_current_workspace` / `require_workspace_role` | Verified |

## 2. Findings & Remediation (Phase 8 Fixes)

| ID | Severity | Area | Finding | Fix Applied |
| --- | --- | --- | --- | --- |
| **SEC-01** | **High** | Data Integrity / Storage (`assets/service.py`) | `delete_asset` deleted the S3 object **before** checking/deleting DB rows and did not check `render_jobs` / `export_records` references, risking orphaned records and irreversible loss of merchant demo footage. | Added `render_jobs` + `export_records` dependency check returning `409 Conflict`, and moved `storage.delete_object()` to execute **after** DB commit succeeds. |
| **SEC-02** | **High** | Data Integrity (`ai/service.py`) | `delete_brief` did not check `approval_items`, `render_jobs`, `export_records`, or `variation_metric_snapshots` before deletion, risking raw `500 IntegrityError` or history loss. | Added explicit dependency guards across all 4 tables returning `409 Conflict` with counts. |
| **SEC-03** | **Medium** | Data Integrity (`products/service.py`, `brands/service.py`) | `delete_product` and `delete_brand` omitted checks for `creative_briefs`, `render_jobs`, `export_records`, and `variation_metric_snapshots`. | Added explicit guards across all dependent historical tables returning `409 Conflict`. |
| **SEC-04** | **Medium** | Race Condition (`brands/service.py`) | `create_brand` checked the Starter 1-brand cap without locking the `Workspace` row (`FOR UPDATE`). | Added `SELECT ... FROM workspaces WHERE id = :id FOR UPDATE` matching briefs, queues, and exports. |
| **SEC-05** | **Medium** | HTTP Hardening (`main.py`, `next.config.ts`) | API and frontend lacked baseline browser security headers. | Added `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `Cache-Control: no-store` on `/api/v1/*`. |

## 3. Additional Verified Controls

- **Cross-tenant isolation / IDOR:** Every tenant query scopes strictly to `workspace_id`; non-members receive `404`.
- **Approval gate & tamper check:** `POST /api/v1/renders` verifies `state == "approved"`, audit event presence, and SHA-256 `creative_fingerprint` (`409 reapproval_required` on post-approval modification).
- **Stripe billing:** Server-side Price ID mapping, webhook signature check, idempotency ledger (`stripe_webhook_events`), out-of-order guard (`last_event_created_at`).
- **CSV import safety:** `5 MB` / `10,000` row limits, strict Decimal/date/currency checks, explicit ad-to-variation mapping.
- **Secret hygiene:** `222+` tracked/workspace files scanned, `0` active `.env` files, `0` exposed keys.

## 4. Residual Risks & Pre-Launch Recommendations

1. **In-memory rate limiter:** Multi-replica API deployments should swap `SlidingWindowRateLimiter` to Redis.
2. **External penetration test:** Schedule an independent penetration test before public enterprise launch.
3. **TLS / HSTS:** Terminate HTTPS at the load balancer/reverse proxy and enable HSTS (`Strict-Transport-Security`).
4. **Live secret rotation:** Generate fresh production keys inside a managed secrets vault (never `.env` files in git).
