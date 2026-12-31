# FrameTest AI — Production Deployment Guide (Phase 7)

## 1. Service Topology

| Service | Dockerfile | Role | Recommended Minimum Sizing |
| --- | --- | --- | --- |
| `frontend` | `frontend/Dockerfile` | Next.js 15 standalone UI (`:3000`) | 0.5–1 vCPU, 512 MB RAM |
| `backend` | `backend/Dockerfile` | FastAPI API (`:8000`) | 1–2 vCPU, 1 GB RAM |
| `worker` | `backend/Dockerfile.worker` | Independent Remotion + FFmpeg + Chromium render worker | **2–4 vCPU, 4–8 GB RAM per concurrent render** |
| `postgres` | Managed Postgres 17 (or Compose `postgres:17-alpine`) | Authoritative DB + render job queue | 1–2 vCPU, 2 GB RAM, persistent volume |
| `object storage` | AWS S3 / Cloudflare R2 / MinIO | Immutable demos & exported MP4s | Private bucket + CORS for presigned PUT/GET |

> **Worker sizing warning:** Headless Chromium + FFmpeg encoding is CPU- and memory-intensive. Keep `RENDER_WORKER_CONCURRENCY=1` on small nodes and scale horizontally with separate worker containers rather than running many concurrent renders on a single small server.

## 2. Integrated Local Compose Stack

```powershell
cp .env.example .env
# Edit .env with a generated 32+ byte JWT_SECRET_KEY (and optional Gemini/Stripe keys)
docker compose up --build
```

Services bound strictly to `127.0.0.1` (PostgreSQL `5432`, MinIO `9000`/`9001`, API `8000`, Frontend `3000`) with persistent named volumes `frametest_postgres_data`, `frametest_minio_data`, and `frametest_render_tmp`.

## 3. Database Migrations

Run migrations **before** switching live traffic to new API/worker builds:
```bash
docker compose exec backend alembic upgrade head
```

## 4. Production Startup Validation

When `APP_ENV=production` or `APP_ENV=staging`, `app/main.py` calls `Settings.validate_production_settings()` and refuses to boot if:
- `JWT_SECRET_KEY` is shorter than 32 characters
- `DATABASE_URL` is not PostgreSQL or still contains placeholder credentials (`changeme`)
- `AUTH_COOKIE_SECURE` is `false`
- S3 credentials (`S3_BUCKET_NAME`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`) are missing

## 5. Health Checks & Monitoring

- **API:** `GET /api/v1/health` (verifies live PostgreSQL `SELECT 1` + integration readiness flags without exposing secrets).
- **Frontend:** HTTP `GET /` on port `3000`.
- **Worker:** Process liveness + binary availability (`ffmpeg`, `chromium`) + structured logs (`LOG_FORMAT=json` recommended in production). Track `queued_jobs`, `processing_jobs`, and `failed_jobs` via `/api/v1/exports/stats`.

## 6. Backup & Recovery

- **PostgreSQL:** Automated daily `pg_dump` / managed PITR snapshots; periodically test restore into an isolated staging DB.
- **Object Storage:** Enable bucket versioning on production S3 buckets so original merchant demo footage can never be accidentally lost.
- **Render Recovery:** Interrupted jobs whose `locked_at` exceeds `RENDER_STALE_LOCK_SECONDS` are automatically reclaimed by healthy workers via `FOR UPDATE SKIP LOCKED`.

## 7. Common Deployment Failures

1. **`Unsafe production configuration` on API startup:** Check mandatory env vars listed in Section 4.
2. **Presigned PUT rejected by browser (CORS):** Add your frontend origin with `PUT`/`GET` and `Content-Type` allowed in the S3 bucket CORS policy.
3. **Worker OOM during 1080×1920 render:** Lower `RENDER_WORKER_CONCURRENCY=1` and raise container RAM to ≥ 4 GB.
4. **Stripe webhook `400 invalid_webhook_signature`:** Ensure `STRIPE_WEBHOOK_SECRET` matches the exact endpoint secret and reverse proxies pass the unmodified raw request body.
