"""Auth rate limiter with default in-memory sliding window and optional Redis backend.

When `REDIS_URL` is configured (and the optional `redis` package is installed),
counters are shared across API replicas via atomic Redis INCR/EXPIRE. Otherwise,
the thread-safe in-process sliding window protects single-instance deployments cleanly.
"""

import logging
import math
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitExceededError

logger = logging.getLogger(__name__)


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window limiter keyed by scope and client IP."""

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
_redis_client_cache: dict[str, object] = {}


def _try_redis_check(redis_url: str, key: str, *, max_attempts: int, window_seconds: int) -> bool:
    """Return True if Redis handled the check, False to fall back to in-memory limiter."""
    try:
        import redis  # type: ignore[import-not-found]
    except ImportError:
        logger.debug("REDIS_URL set but optional 'redis' package not installed; using memory.")
        return False
    try:
        client = _redis_client_cache.get(redis_url)
        if client is None:
            client = redis.from_url(redis_url, socket_connect_timeout=1.0, socket_timeout=1.0)
            _redis_client_cache[redis_url] = client
        rkey = f"ft:ratelimit:{key}"
        pipe = client.pipeline()  # type: ignore[attr-defined]
        pipe.incr(rkey)
        pipe.ttl(rkey)
        count, ttl = pipe.execute()
        if int(ttl) < 0:
            client.expire(rkey, window_seconds)  # type: ignore[attr-defined]
            ttl = window_seconds
        if int(count) > max_attempts:
            raise RateLimitExceededError(retry_after_seconds=max(1, int(ttl)))
        return True
    except RateLimitExceededError:
        raise
    except Exception as exc:
        logger.warning("Redis rate limiter unavailable (%s); falling back to memory.", exc)
        return False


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
        key = f"{scope}:{client_ip}"
        if settings.redis_url.strip():
            handled = _try_redis_check(
                settings.redis_url.strip(),
                key,
                max_attempts=settings.auth_rate_limit_attempts,
                window_seconds=settings.auth_rate_limit_window_seconds,
            )
            if handled:
                return
        auth_rate_limiter.check(
            key,
            max_attempts=settings.auth_rate_limit_attempts,
            window_seconds=settings.auth_rate_limit_window_seconds,
        )

    return _dependency
