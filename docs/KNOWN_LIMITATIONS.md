# FrameTest AI — Known Limitations & Unverified Integrations (Phase 8)

## 1. Verification Status Matrix

| Subsystem | Status | Notes |
| --- | --- | --- |
| PostgreSQL 17.4 Schema & Migrations (`0001`–`0006`) | **Implemented & Locally Verified** | Upgrade, `downgrade base → upgrade head` round-trip, constraints & locking verified |
| Auth, RBAC, CSRF, Multi-Tenancy | **Implemented & Locally Verified** | Real PostgreSQL integration tests passing |
| Brands, Products & Claims Guardrails | **Implemented & Locally Verified** | Concurrency locking + delete-integrity guards verified |
| Direct-to-S3 Upload Workflow & Validation | **Tested with Mock Provider** | `InMemoryStorageAdapter` verified; **live AWS S3 / R2 / MinIO unverified** (no credentials) |
| Gemini Creative Generation & Claim Validator | **Tested with Mock Provider** | Deterministic provider + `httpx.MockTransport` verified; **live Gemini API unverified** (no `GEMINI_API_KEY`) |
| Approval Queues & Authenticity Checklist | **Implemented & Locally Verified** | Row-locked limits, checklist, overrides & audit logs verified |
| Remotion + Chrome + FFmpeg Rendering | **Implemented & Locally Verified** | Real MP4s rendered across all 4 aspect ratios (`9:16`, `4:5`, `1:1`, `16:9`), portrait/landscape/square, audio/silent, and corrupted input rejection verified via FFprobe |
| Stripe Billing, Checkout, Portal & Webhooks | **Tested with Mock Provider** | Official SDK wired; **live Stripe Test Mode webhook delivery unverified** (no Stripe keys) |
| Meta Ads Manager CSV Analytics | **Implemented & Locally Verified** | Parsing, aliases, dedupe, zero-denom KPIs, multi-currency suppression & insights verified |
| Docker Builds & Compose Runtime | **Not Yet Executed Locally** | Dockerfiles & `docker-compose.yml` YAML validated; **`docker` CLI is not installed on this Windows host** |
| Browser E2E (Playwright) | **Not Yet Executed Locally** | `playwright` is not installed locally; frontend verified via `tsc --noEmit` + Next.js 15 standalone build |

## 2. Technical Limitations to Know Before Launch

1. **Bundled FFmpeg build:** Remotion's bundled `@remotion/compositor-*` FFmpeg includes minimal demuxers (works for MP4/MOV/image2pipe/H.264/AAC). Install system FFmpeg if custom filter graphs are added later.
2. **In-memory auth rate limiter:** Effective per API process; multi-replica production deployments should move counters to Redis.
3. **CSV import format:** Currently JSON payload (`file.text()` capped at `5 MB` / `10,000` rows) to avoid extra multipart dependencies; Meta Ads API OAuth sync is not included in Phase 8.
4. **Render worker sizing:** Headless Chrome + FFmpeg requires ~2–4 vCPU and 4–8 GB RAM per concurrent render. Run `RENDER_WORKER_CONCURRENCY=1` on small instances and scale worker containers horizontally.
5. **Headless Chrome sandbox:** On Windows restricted sandboxes, Chrome headless requires normal OS process/loopback access to bind CDP and serve the ephemeral source-video range server.
6. **Starlette deprecation warnings:** 1 remaining `httpx2` warning in `fastapi.testclient` (non-blocking test-client library notice).
