# FrameTest AI — Production Readiness Checklist (Phase 8)

## Code, Quality & Security Gates (Local)
- [x] All 12 backend domain modules active (`auth`, `users`, `workspaces`, `brands`, `products`, `assets`, `ai`, `approvals`, `video_rendering`, `exports`, `analytics`, `billing`).
- [x] Complete 17-step customer journey verified end-to-end against PostgreSQL 17.4.
- [x] All 87 FastAPI routes audited for auth/RBAC coverage.
- [x] Delete-integrity guards protect historical brands, products, briefs, media, renders, exports, and analytics (`409 Conflict`).
- [x] HTTP security headers applied on both FastAPI and Next.js (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`, `no-store` on `/api/v1/*`).
- [x] `GET /api/v1/health` and `GET /api/v1/health/ready` report live PostgreSQL status and honest service readiness without leaking secrets.
- [x] Ruff lint clean, `video-engine` TypeScript clean, `frontend` TypeScript clean, Next.js 15 standalone build clean.
- [x] Secret scan clean (`0` active `.env` files, `0` hardcoded secrets).

## Pre-Launch Manual Actions Required (External Infrastructure)
- [ ] Run `docker compose up --build` on a Docker host and verify container startup, migrations, MinIO bucket init, and graceful worker shutdown.
- [ ] Provision managed PostgreSQL 17 with automated daily backups / PITR and set strong `DATABASE_URL`.
- [ ] Provision private S3 / R2 bucket with versioning + CORS (`PUT`, `GET`, `Content-Type` from frontend origin) and set `S3_*` credentials.
- [ ] Set `GEMINI_API_KEY` and test a live brief generation end-to-end.
- [ ] Create Stripe Starter & Agency monthly Prices, enable Customer Portal, configure webhook endpoint (`STRIPE_WEBHOOK_SECRET`), and verify live Test Mode checkout → webhook → portal flow.
- [ ] Generate a cryptographically random `JWT_SECRET_KEY` (≥ 32 chars), set `APP_ENV=production`, `AUTH_COOKIE_SECURE=true`, and terminate TLS/HTTPS at the ingress proxy.
- [ ] Replace in-memory `SlidingWindowRateLimiter` with Redis if running > 1 API replica.
- [ ] Run Playwright browser E2E tests against the deployed staging URL (desktop + mobile).
- [ ] Complete an independent penetration test prior to public GA launch.
