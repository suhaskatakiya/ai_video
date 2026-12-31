# FrameTest AI — Render Worker Setup Guide (Phase 6)

This guide covers local development and production deployment for the asynchronous Remotion + FFmpeg render worker.

## 1. Prerequisites

1. **PostgreSQL 17** running with migrations applied through `20261230_0005` (`alembic upgrade head`).
2. **Node.js 20+** and `pnpm` with `video-engine/` dependencies installed:
   ```powershell
   pnpm --dir video-engine install
   ```
3. **FFmpeg & FFprobe:** Automatically discovered from Remotion's bundled `@remotion/compositor-*` package inside `video-engine/node_modules/.pnpm` when `FFMPEG_PATH` / `FFPROBE_PATH` are left blank. For custom system installs, set `FFMPEG_PATH` and `FFPROBE_PATH` explicitly.
   > **Note on Remotion's bundled FFmpeg:** The compositor binary is compiled with minimal demuxers (`mp4`/`mov`, `image2pipe`, `h264`, `libx264`, `aac`, `lavfi`). It is suitable for all Remotion MP4 renders and probing, while advanced filters like `testsrc` require a full system FFmpeg build.
4. **Headless Browser (Chrome / Chromium / Edge):** Auto-discovered across standard Windows and Linux paths, or override via `VIDEO_ENGINE_BROWSER_EXECUTABLE`.
5. **S3-Compatible Object Storage:** Required for real end-to-end download/upload (`S3_BUCKET_NAME`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, optional `S3_ENDPOINT_URL` for MinIO/R2).

## 2. Environment Variables (`backend/.env`)

```env
VIDEO_ENGINE_DIR=
VIDEO_ENGINE_NODE_PATH=node
VIDEO_ENGINE_BROWSER_EXECUTABLE=
VIDEO_ENGINE_TMP_DIR=
FFMPEG_PATH=
FFPROBE_PATH=
RENDER_TIMEOUT_SECONDS=300
RENDER_STALE_LOCK_SECONDS=600
RENDER_DEFAULT_FPS=30
```

Do **not** commit real credentials or downloaded browser/FFmpeg binaries into Git. `video-engine/out/` is ignored by `.gitignore`.

## 3. Running the Worker

The worker uses PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` so you can safely run **multiple worker processes** without duplicate rendering or an external message broker for initial scale.

### Continuous worker loop
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.modules.video_rendering.worker --poll-interval 2.0
```

### Single-job execution (cron / smoke tests)
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.modules.video_rendering.worker --once
```

## 4. Reliability, Retries & Crash Recovery

- **Duplicate prevention:** Each claim locks a single row using `FOR UPDATE SKIP LOCKED` and stamps `worker_id` and `locked_at`.
- **Stale lock recovery:** If a worker crashes mid-render, another worker automatically reclaims any `processing` job whose `locked_at` is older than `RENDER_STALE_LOCK_SECONDS` (default 600s) and increments `attempts`.
- **Temp cleanup:** Each render creates an isolated temp folder (`ft-render-<job_prefix>-*`) removed unconditionally in `finally`.
- **Sanitized failures:** Worker errors are truncated and recorded in `render_jobs.error_code` / `render_jobs.error_message` without exposing secrets or full filesystem credentials.
- **Idempotency:** If an `ExportRecord` already exists for `render_job_id`, execution resolves to `completed` without inserting duplicate records or double-charging.

## 5. Multi-Worker Scaling Path

For high-volume production bursts, multiple container replicas of `python -m app.modules.video_rendering.worker` can scale horizontally against PostgreSQL. When queue throughput justifies dedicated infrastructure, the `VideoRenderRunner` and `worker.py` entry point can be swapped to Celery/SQS/Cloud Run Jobs without changing API contracts or database models.
