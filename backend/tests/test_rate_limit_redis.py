"""Tests for optional Redis rate limiter fallback safety (Phase 10)."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.rate_limit import auth_rate_limiter


def test_rate_limiter_falls_back_safely_when_redis_unavailable(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:6399/0")
    get_settings.cache_clear()
    auth_rate_limiter.reset()

    res = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrongpassword123"},
    )
    # Must NOT return 500 when Redis is unreachable — falls back to in-memory limiter
    assert res.status_code == 401
    get_settings.cache_clear()
