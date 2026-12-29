"""In-memory sliding-window rate limiter for authentication endpoints.

Note: In multi-replica production deployments, replace the in-process store
with Redis-backed counters. For single-instance and Phase 2 local/staging use,
this protects auth routes against brute-force bursts cleanly.
"""

import math
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitExceededError


class SlidingWindowRateLimiter:
    """Thread-safe sliding window limiter keyed by endpoint scope and client IP."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, *, max_attempts: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_attempts:
                retry_after = max(1, math.ceil(window_seconds - (now - bucket[0])))
                raise RateLimitExceededError(retry_after_seconds=retry_after)
            bucket.append(now)

    def reset(self) -> None:
        """Clear all tracked counters (used between tests)."""
        with self._lock:
            self._buckets.clear()


auth_rate_limiter = SlidingWindowRateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit_auth(scope: str):
    """FastAPI dependency enforcing rate limits on auth endpoints."""

    async def _dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        client_ip = get_client_ip(request)
        auth_rate_limiter.check(
            f"{scope}:{client_ip}",
            max_attempts=settings.auth_rate_limit_attempts,
            window_seconds=settings.auth_rate_limit_window_seconds,
        )

    return _dependency
