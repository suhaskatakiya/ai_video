# FrameTest AI — Staging Deployment Guide (Phase 10)

## 1. Architecture Summary

`docker-compose.yml` defines the complete staging/local-integrated stack:

1. `postgres` — PostgreSQL 17 Alpine (loopback-bound, persistent volume `frametest_postgres_data`, `pg_isready` healthcheck).
2. `migrate` — One-shot `alembic upgrade head` container (`restart: "no"`). **`backend` and `worker` wait for `migrate` to exit `0` before booting** (fixed in Phase 10).
3. `minio` + `minio-init` — Local S3-compatible object storage + automatic bucket creation (`frametest_minio_data`).
4. `backend` — FastAPI API on `:8000` (non-root `appuser`, JSON logs, `/api/v1/health` check).
5. `worker` — Independent Remotion + FFmpeg + Chromium render worker (non-root `workeruser`, `stop_grace_period: 60s`, persistent temp volume).
6. `frontend` — Next.js 15 standalone UI on `:3000` (non-root `nextjs`, `mkdir -p /app/public` fix applied in Phase 10).

## 2. Exact Commands on a Docker-Enabled Host

```bash
# 1. Copy and populate environment secrets (never commit .env!)
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"  # -> JWT_SECRET_KEY

# 2. Validate Compose configuration
docker compose config

# 3. Build all images and start the full stack
docker compose up --build -d

# 4. Verify container health and migration completion
docker compose ps
docker compose logs migrate
python3 scripts/verify_staging.py --api-url http://127.0.0.1:8000

# 5. Inspect worker logs and test graceful restart
docker compose logs -f worker
docker compose restart backend worker

# 6. Clean shutdown (preserves named volumes)
docker compose down
```

## 3. Important Note on Browser Direct-to-MinIO Uploads

Inside Compose, `backend` reaches MinIO at `http://minio:9000`. Presigned upload/download URLs signed with `http://minio:9000` are **not directly reachable from a host browser** unless you either:
- Use a real cloud S3 / Cloudflare R2 endpoint (recommended for staging), OR
- Configure host-resolvable MinIO alias (`127.0.0.1 minio` in local hosts file) and matching MinIO CORS policy.

## 4. Production Sizing Reminder

- `backend`: 1–2 vCPU, 1 GB RAM
- `frontend`: 0.5–1 vCPU, 512 MB RAM
- `worker`: **2–4 vCPU, 4–8 GB RAM per concurrent render** (`RENDER_WORKER_CONCURRENCY=1` initially; scale horizontally)
- `postgres`: Managed PostgreSQL 17 with daily backups / PITR in production
