# FrameTest AI — Production Security Checklist (Phase 7)

## Authentication, Sessions & Access Control
- [x] Passwords hashed with Argon2id; never logged or returned in API responses.
- [x] Short-lived JWTs (15 min) + SHA-256 hashed rotating refresh tokens with reuse family revocation.
- [x] `HttpOnly` cookies + double-submit CSRF header (`X-CSRF-Token`) on cookie-authenticated mutations.
- [x] `AUTH_COOKIE_SECURE=true` enforced in `production`/`staging`.
- [x] Workspace isolation enforced via `workspace_id` checks on every query (`404` for cross-tenant IDOR).
- [x] RBAC enforced (`OWNER`, `ADMIN`, `EDITOR`, `VIEWER`) — billing mutations restricted to `OWNER`/`ADMIN`.

## Stripe Billing Security
- [x] Official `stripe` SDK; zero raw card/CVC storage.
- [x] Server-side Price ID mapping (`STRIPE_STARTER_PRICE_ID`, `STRIPE_AGENCY_PRICE_ID`) — client prices/amounts ignored.
- [x] Webhook signature verification (`Stripe-Signature` + `STRIPE_WEBHOOK_SECRET`).
- [x] Webhook idempotency table (`stripe_webhook_events`) + out-of-order protection (`last_event_created_at`).
- [x] Entitlements never granted from frontend redirects.

## Analytics & CSV Security
- [x] `5 MB` / `10,000` row caps on CSV imports.
- [x] Strict decimal/integer/ISO-currency/date validation; zero SQL concatenation.
- [x] Explicit variation mapping (no guessing) + SHA-256 file deduplication + deterministic row `dedupe_key`.

## Infrastructure & Containers
- [x] Non-root runtime users in `backend/Dockerfile`, `backend/Dockerfile.worker`, and `frontend/Dockerfile`.
- [x] PostgreSQL and MinIO bound to `127.0.0.1` inside `docker-compose.yml` — never exposed publicly.
- [x] Active `.env` files blocked by `.gitignore` and `.dockerignore`.
- [ ] **Pre-launch manual step:** Terminate TLS at load balancer/reverse proxy (HTTPS required for secure cookies & Stripe webhooks).
- [ ] **Pre-launch manual step:** Rotate `JWT_SECRET_KEY`, DB password, S3 keys, `GEMINI_API_KEY`, and Stripe live keys in a secrets manager.
