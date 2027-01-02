# FrameTest AI — Live Integration Test Results (Phase 10)

This report strictly separates verified real execution from mocked/deterministic tests and unverified external dependencies.

| Integration | Status Label | What Was Actually Executed | Missing for Live Verification |
| --- | --- | --- | --- |
| **PostgreSQL 17.4 + Alembic (`0001`–`0007`)** | **LIVE VERIFIED** (local PG 17.4) | Upgrade, `downgrade base → upgrade head`, row-level locking (`FOR UPDATE`), `SKIP LOCKED`, all 70 pytest tests | Managed cloud PostgreSQL URL & PITR backup drill |
| **Remotion + Chrome + FFmpeg/FFprobe** | **LIVE VERIFIED** (local Windows) | 4 aspect ratios (`9:16`, `4:5`, `1:1`, `16:9`), portrait/landscape/square, silent/audio, 60fps, 1s short clip, long copy wrapping, corrupt MP4 rejection | Verify inside Linux `Dockerfile.worker` container |
| **Google Gemini API** | **MOCK VERIFIED ONLY** | Real REST adapter (`x-goog-api-key`, JSON schema, retries, timeout, 429 handling, latency/token logging) tested via `httpx.MockTransport` + `DeterministicMockCreativeProvider` | Supply `GEMINI_API_KEY` & run 1 controlled live brief |
| **S3-Compatible Storage (AWS/R2/MinIO)** | **MOCK VERIFIED ONLY** | Real `boto3` adapter (`S3ObjectStorageAdapter`), presigned URLs, magic-byte/MIME/SHA-256 validation, post-commit deletion tested via `InMemoryStorageAdapter` | Supply `S3_*` credentials + CORS bucket (or run MinIO on Docker host) |
| **Stripe Billing & Webhooks** | **MOCK VERIFIED ONLY** | Official `stripe-12.5.2` SDK wired; checkout, customer reuse, portal, signature check, idempotency, out-of-order guard, grace period tested via `FakeStripeProvider` | Supply Stripe Test Mode keys (`sk_test_...`, `whsec_...`, Price IDs) & run `stripe listen` test |
| **Redis-Backed Rate Limiter** | **MOCK VERIFIED ONLY** (fallback verified) | Optional `REDIS_URL` support with safe fallback to in-memory sliding window when blank or unavailable | Provision Redis & verify shared multi-replica counters |
| **Docker Build & Compose Runtime** | **NOT VERIFIED** | `docker-compose.yml` YAML validated (7 services incl. `migrate`), `frontend/Dockerfile` missing-`public/` bug fixed | `docker` CLI is not installed on this Windows host |

> **Zero credentials invented:** Environment audit confirmed `GEMINI_API_KEY`, `S3_*`, `STRIPE_*`, and `REDIS_URL` are unset and zero active `.env` files exist in the workspace.
