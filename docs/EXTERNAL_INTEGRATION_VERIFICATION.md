# FrameTest AI — External Integration Verification Status (Phase 9)

This document honestly distinguishes what was tested locally vs. against mocked adapters vs. what still requires live external credentials.

| Integration | Locally Tested (Real) | Tested via Deterministic Adapter / Mock | Live Cloud Verified | Required Manual Action |
| --- | --- | --- | --- | --- |
| **PostgreSQL 17.4 + Alembic** | **Yes** (`0001`–`0007`, round-trip, locking) | N/A | N/A (local PG 17.4) | Provision managed PG 17 + daily backups |
| **Remotion + Chrome + FFmpeg/FFprobe** | **Yes** (all 4 ratios, 60fps, silent, long text, corrupt input) | Unit runner in pytest | N/A (runs in worker) | Test inside Docker worker container |
| **Google Gemini API** | Config & readiness probe | **Yes** (`DeterministicMockCreativeProvider` + `httpx.MockTransport` retry/error tests) | **No** | Supply `GEMINI_API_KEY` & run 1 live brief |
| **S3-Compatible Storage (AWS/R2/MinIO)** | Config & key/MIME/magic-byte validation | **Yes** (`InMemoryStorageAdapter` upload/SHA-256/failure tests) | **No** | Supply `S3_*` credentials + bucket CORS |
| **Stripe Billing & Webhooks** | Official SDK wired, signature/price/entitlement guards | **Yes** (`FakeStripeProvider` checkout, portal, webhook replay, out-of-order) | **No** | Supply Stripe Test/Live keys + webhook endpoint |
| **Docker & Compose Runtime** | YAML validated, non-root Dockerfiles authored | N/A | **No** (`docker` CLI absent) | Run `docker compose up --build` on Docker host |
| **Playwright Browser E2E** | Next.js build + 12/12 HTTP/header smoke test | N/A | **No** (`playwright` absent) | Run Playwright against staging URL |
