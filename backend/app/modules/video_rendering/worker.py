"""Standalone PostgreSQL-backed asynchronous Remotion render worker.

Usage:
    python -m app.modules.video_rendering.worker
    python -m app.modules.video_rendering.worker --once
    python -m app.modules.video_rendering.worker --concurrency 2

Uses PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` so multiple worker threads
or container replicas safely poll the same queue without duplicate job processing.
"""

import argparse
import logging
import signal
import socket
import threading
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


def _worker_slot_loop(
    *,
    worker_id: str,
    storage: ObjectStorageProvider,
    runner: VideoRenderRunner,
    settings: Settings,
    poll_interval_seconds: float,
    stop_event: threading.Event,
) -> None:
    logger.info("Render worker slot started id=%s", worker_id)
    while not stop_event.is_set():
        try:
            processed = process_next_queued_job(
                worker_id=worker_id,
                storage=storage,
                runner=runner,
                settings=settings,
            )
        except Exception:
            logger.exception("Worker slot %s encountered unexpected loop error", worker_id)
            processed = None
        if processed is None:
            stop_event.wait(timeout=poll_interval_seconds)
    logger.info("Render worker slot stopped gracefully id=%s", worker_id)


def run_worker_loop(
    *,
    poll_interval_seconds: float | None = None,
    concurrency: int | None = None,
    once: bool = False,
) -> None:
    settings = get_settings()
    configure_logging(log_level=settings.log_level, log_format=settings.log_format)
    effective_poll = (
        poll_interval_seconds
        if poll_interval_seconds is not None
        else settings.render_worker_poll_interval_seconds
    )
    effective_concurrency = (
        concurrency if concurrency is not None else settings.render_worker_concurrency
    )
    base_id = f"{socket.gethostname()}-{uuid4().hex[:8]}"
    storage = S3ObjectStorageAdapter(settings)
    runner = RemotionRenderRunner(settings)

    if once:
        process_next_queued_job(
            worker_id=f"{base_id}-0",
            storage=storage,
            runner=runner,
            settings=settings,
        )
        return

    stop_event = threading.Event()

    def _handle_signal(signum: int, _frame: object) -> None:
        logger.info("Received signal %s; draining active renders before exit...", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    logger.info(
        "Starting FrameTest AI render worker base_id=%s concurrency=%d poll=%.1fs",
        base_id,
        effective_concurrency,
        effective_poll,
    )
    if effective_concurrency <= 1:
        _worker_slot_loop(
            worker_id=f"{base_id}-0",
            storage=storage,
            runner=runner,
            settings=settings,
            poll_interval_seconds=effective_poll,
            stop_event=stop_event,
        )
        return

    threads = [
        threading.Thread(
            target=_worker_slot_loop,
            kwargs={
                "worker_id": f"{base_id}-{idx}",
                "storage": storage,
                "runner": runner,
                "settings": settings,
                "poll_interval_seconds": effective_poll,
                "stop_event": stop_event,
            },
            daemon=False,
            name=f"render-worker-{idx}",
        )
        for idx in range(effective_concurrency)
    ]
    for thread in threads:
        thread.start()
    while not stop_event.is_set():
        time.sleep(0.5)
    for thread in threads:
        thread.join(timeout=settings.render_timeout_seconds + 10)


def main() -> None:
    parser = argparse.ArgumentParser(description="FrameTest AI PostgreSQL render worker")
    parser.add_argument("--once", action="store_true", help="Process at most one job and exit")
    parser.add_argument("--poll-interval", type=float, default=None)
    parser.add_argument("--concurrency", type=int, default=None)
    args = parser.parse_args()
    run_worker_loop(
        poll_interval_seconds=args.poll_interval,
        concurrency=args.concurrency,
        once=args.once,
    )


if __name__ == "__main__":
    main()
