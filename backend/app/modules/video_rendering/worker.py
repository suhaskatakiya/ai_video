"""Standalone PostgreSQL-backed asynchronous Remotion render worker.

Usage:
    python -m app.modules.video_rendering.worker
    python -m app.modules.video_rendering.worker --once

Uses PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` so multiple worker replicas
can safely poll the same queue without duplicate job processing.
"""

import argparse
import logging
import socket
import time
from uuid import uuid4

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.core.storage import ObjectStorageProvider, S3ObjectStorageAdapter
from app.db.session import get_session_factory
from app.modules.video_rendering.models import RenderJob
from app.modules.video_rendering.runner import RemotionRenderRunner, VideoRenderRunner
from app.modules.video_rendering.service import VideoRenderingService

logger = logging.getLogger(__name__)


def process_next_queued_job(
    *,
    worker_id: str,
    storage: ObjectStorageProvider,
    runner: VideoRenderRunner,
    settings: Settings,
) -> RenderJob | None:
    """Claim and execute at most one queued or stale-locked render job."""
    session_local = get_session_factory()
    db = session_local()
    try:
        job = VideoRenderingService.claim_next_job(db, worker_id=worker_id, settings=settings)
        if job is None:
            return None
        logger.info("Worker %s claimed render job %s (attempt %d)", worker_id, job.id, job.attempts)
        return VideoRenderingService.execute_claimed_job(
            db,
            job_id=job.id,
            worker_id=worker_id,
            storage=storage,
            runner=runner,
            settings=settings,
        )
    finally:
        db.close()


def run_worker_loop(*, poll_interval_seconds: float = 2.0, once: bool = False) -> None:
    settings = get_settings()
    configure_logging(log_level=settings.log_level, log_format=settings.log_format)
    worker_id = f"{socket.gethostname()}-{uuid4().hex[:8]}"
    storage = S3ObjectStorageAdapter(settings)
    runner = RemotionRenderRunner(settings)

    logger.info("Starting FrameTest AI render worker id=%s (once=%s)", worker_id, once)
    while True:
        processed = process_next_queued_job(
            worker_id=worker_id,
            storage=storage,
            runner=runner,
            settings=settings,
        )
        if once:
            break
        if processed is None:
            time.sleep(poll_interval_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(description="FrameTest AI PostgreSQL render worker")
    parser.add_argument("--once", action="store_true", help="Process at most one job and exit")
    parser.add_argument("--poll-interval", type=float, default=2.0)
    args = parser.parse_args()
    run_worker_loop(poll_interval_seconds=args.poll_interval, once=args.once)


if __name__ == "__main__":
    main()
