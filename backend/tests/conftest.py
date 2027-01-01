"""Shared pytest fixtures targeting real PostgreSQL + deterministic in-memory S3 mock."""

import hashlib
import os
import secrets
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.storage import (
    ObjectStorageProvider,
    PresignedUploadTarget,
    StoredObjectInfo,
    get_storage_provider,
)
from app.db.session import get_engine, get_session_factory, reset_db_caches
from app.main import create_application

TEST_JWT_SECRET = secrets.token_urlsafe(48)
DEFAULT_TEST_DB_URL = (
    "postgresql+psycopg://frametest:frametest_dev@127.0.0.1:5433/frametest_ai_test"
)


class InMemoryStorageAdapter(ObjectStorageProvider):
    """Deterministic in-memory S3 stand-in used strictly for automated tests."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put_fake_object(self, object_key: str, data: bytes, content_type: str) -> None:
        self.objects[object_key] = (data, content_type)

    def is_configured(self) -> bool:
        return True

    def create_presigned_upload(
        self,
        *,
        object_key: str,
        content_type: str,
        expires_in_seconds: int = 900,
    ) -> PresignedUploadTarget:
        return PresignedUploadTarget(
            object_key=object_key,
            upload_url=f"https://mock-s3.local/upload/{object_key}?exp={expires_in_seconds}",
            method="PUT",
            expires_in_seconds=expires_in_seconds,
            content_type=content_type,
            headers={"Content-Type": content_type},
        )

    def create_presigned_download_url(
        self,
        *,
        object_key: str,
        expires_in_seconds: int = 900,
    ) -> str:
        return f"https://mock-s3.local/download/{object_key}?exp={expires_in_seconds}"

    def head_object(self, *, object_key: str) -> StoredObjectInfo | None:
        item = self.objects.get(object_key)
        if item is None:
            return None
        data, content_type = item
        return StoredObjectInfo(
            object_key=object_key,
            content_length=len(data),
            content_type=content_type,
            etag=hashlib.md5(data).hexdigest(),
        )

    def read_object_prefix(self, *, object_key: str, num_bytes: int = 64) -> bytes:
        data, _ = self.objects[object_key]
        return data[:num_bytes]

    def compute_object_sha256(self, *, object_key: str) -> str:
        data, _ = self.objects[object_key]
        return hashlib.sha256(data).hexdigest()

    def download_object_to_file(self, *, object_key: str, destination_path: str) -> int:
        from pathlib import Path

        if object_key not in self.objects:
            raise FileNotFoundError(f"Missing mock storage object: {object_key}")
        data, _ = self.objects[object_key]
        dest = Path(destination_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return len(data)

    def upload_file_to_object(
        self, *, source_path: str, object_key: str, content_type: str
    ) -> int:
        from pathlib import Path

        data = Path(source_path).read_bytes()
        self.objects[object_key] = (data, content_type)
        return len(data)

    def delete_object(self, *, object_key: str) -> None:
        self.objects.pop(object_key, None)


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
def mock_storage() -> InMemoryStorageAdapter:
    return InMemoryStorageAdapter()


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
                    "TRUNCATE TABLE pilot_feedback, variation_metric_snapshots, analytics_imports, "
                    "stripe_webhook_events, subscriptions, billing_customers, "
                    "usage_ledger_entries, export_records, render_jobs, "
                    "approval_history_events, review_comments, approval_items, "
                    "approval_queues, ad_variations, ai_generation_runs, creative_briefs, "
                    "media_assets, products, brands, refresh_tokens, "
                    "workspace_members, workspaces, users RESTART IDENTITY CASCADE"
                )
            )


@pytest.fixture()
def client(mock_storage: InMemoryStorageAdapter) -> TestClient:
    app = create_application()
    app.dependency_overrides[get_storage_provider] = lambda: mock_storage
    return TestClient(app)


def csrf_headers(client: TestClient, cookie_name: str = "ft_csrf_token") -> dict[str, str]:
    token = client.cookies.get(cookie_name)
    return {"X-CSRF-Token": token} if token else {}


def workspace_headers(client: TestClient, workspace_id: str) -> dict[str, str]:
    headers = csrf_headers(client)
    headers["X-Workspace-ID"] = workspace_id
    return headers
