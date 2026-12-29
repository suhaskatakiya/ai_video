"""Shared pytest fixtures targeting an isolated real PostgreSQL test database."""

import os
import secrets
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import auth_rate_limiter
from app.db.session import get_engine, get_session_factory, reset_db_caches
from app.main import create_application

# Generate an ephemeral signing key per test run (never hardcoded).
TEST_JWT_SECRET = secrets.token_urlsafe(48)
DEFAULT_TEST_DB_URL = (
    "postgresql+psycopg://frametest:frametest_dev@127.0.0.1:5433/frametest_ai_test"
)


@pytest.fixture(scope="session", autouse=True)
def configure_test_environment() -> Generator[None, None, None]:
    os.environ.setdefault("APP_ENV", "test")
    os.environ.setdefault("DATABASE_URL", os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DB_URL))
    os.environ.setdefault("JWT_SECRET_KEY", TEST_JWT_SECRET)
    os.environ.setdefault("AUTH_COOKIE_SECURE", "false")
    os.environ.setdefault("RATE_LIMIT_ENABLED", "true")
    os.environ.setdefault("AUTH_RATE_LIMIT_ATTEMPTS", "50")
    get_settings.cache_clear()
    reset_db_caches()
    yield
    reset_db_caches()
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def reset_rate_limiter() -> Generator[None, None, None]:
    auth_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Yield a real PostgreSQL session with clean tables per test."""
    engine = get_engine()
    session_local = get_session_factory()
    session = session_local()
    try:
        yield session
    finally:
        session.close()
        with engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE refresh_tokens, workspace_members, workspaces, users "
                    "RESTART IDENTITY CASCADE"
                )
            )


@pytest.fixture()
def client() -> TestClient:
    app = create_application()
    return TestClient(app)


def csrf_headers(client: TestClient, cookie_name: str = "ft_csrf_token") -> dict[str, str]:
    token = client.cookies.get(cookie_name)
    return {"X-CSRF-Token": token} if token else {}
