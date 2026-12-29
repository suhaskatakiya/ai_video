"""Integration tests for PostgreSQL authentication, JWT, rotation, reuse, CSRF, and rate limits."""

from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import hash_token
from app.modules.auth.models import RefreshToken
from app.modules.users.models import User
from app.modules.workspaces.models import WorkspaceRole
from tests.conftest import csrf_headers

VALID_PASSWORD = "StrongPassword!2026"


def test_register_creates_user_workspace_and_secure_cookies(
    client: TestClient, db_session: Session
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Founder@KestrelHome.com",
            "full_name": "Jordan Patel",
            "password": VALID_PASSWORD,
            "workspace_name": "Kestrel Homeware",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "founder@kestrelhome.com"
    assert "password_hash" not in body["user"]
    assert "password" not in body["user"]
    assert body["default_workspace"]["name"] == "Kestrel Homeware"
    assert body["default_workspace"]["role"] == WorkspaceRole.OWNER.value
    assert body["default_workspace"]["plan"] == "starter"

    # Cookies set securely
    assert client.cookies.get("ft_access_token")
    assert client.cookies.get("ft_refresh_token")
    assert client.cookies.get("ft_csrf_token")

    # Verify Argon2id password hash & SHA-256 refresh token digest stored in PostgreSQL
    user = db_session.execute(
        select(User).where(User.email == "founder@kestrelhome.com")
    ).scalar_one()
    assert user.password_hash.startswith("$argon2id$")

    raw_refresh = client.cookies.get("ft_refresh_token")
    assert raw_refresh is not None
    stored_token = db_session.execute(
        select(RefreshToken).where(RefreshToken.user_id == user.id)
    ).scalar_one()
    assert stored_token.token_hash != raw_refresh
    assert stored_token.token_hash == hash_token(raw_refresh)


def test_duplicate_registration_returns_409(client: TestClient, db_session: Session) -> None:
    _ = db_session
    payload = {
        "email": "dup@example.com",
        "full_name": "Alex Rivera",
        "password": VALID_PASSWORD,
    }
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/v1/auth/register", json={**payload, "email": "DUP@example.com"})
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "conflict"


def test_invalid_email_rejected(client: TestClient, db_session: Session) -> None:
    _ = db_session
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "full_name": "Alex", "password": VALID_PASSWORD},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_weak_password_rejected_without_echoing_input(
    client: TestClient, db_session: Session
) -> None:
    _ = db_session
    weak = "weakpass"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "weak@example.com", "full_name": "Alex Rivera", "password": weak},
    )
    assert response.status_code == 422
    assert weak not in response.text


def test_login_success_and_generic_failure_messages(
    client: TestClient, db_session: Session
) -> None:
    _ = db_session
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "login@example.com",
            "full_name": "Maya Chen",
            "password": VALID_PASSWORD,
        },
    )
    assert reg.status_code == 201

    # Clear cookies to test fresh login
    client.cookies.clear()

    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "WrongPassword!99"},
    )
    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "ghost@example.com", "password": VALID_PASSWORD},
    )
    assert bad_pw.status_code == 401
    assert unknown_email.status_code == 401
    # Generic identical message prevents account enumeration
    assert bad_pw.json()["error"]["message"] == unknown_email.json()["error"]["message"]

    good = client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": VALID_PASSWORD},
    )
    assert good.status_code == 200
    assert good.json()["user"]["email"] == "login@example.com"


def test_protected_endpoint_requires_auth(client: TestClient, db_session: Session) -> None:
    _ = db_session
    client.cookies.clear()
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "missing_token"


def test_expired_access_token_rejected(client: TestClient, db_session: Session) -> None:
    _ = db_session
    settings = get_settings()
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "exp@example.com", "full_name": "Taylor Lin", "password": VALID_PASSWORD},
    )
    user_id = reg.json()["user"]["id"]
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": user_id,
            "jti": "expired-jti",
            "iss": settings.jwt_issuer,
            "type": "access",
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "token_expired"


def test_refresh_rotation_and_reuse_detection(client: TestClient, db_session: Session) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "rotate@example.com", "full_name": "Sam Brooks", "password": VALID_PASSWORD},
    )
    assert reg.status_code == 201
    old_refresh = client.cookies.get("ft_refresh_token")
    old_csrf = client.cookies.get("ft_csrf_token")
    assert old_refresh and old_csrf

    # Successful rotation
    rotated = client.post("/api/v1/auth/refresh", headers=csrf_headers(client))
    assert rotated.status_code == 200
    new_refresh = client.cookies.get("ft_refresh_token")
    assert new_refresh and new_refresh != old_refresh

    # Both tokens share the same family_id; old token is revoked.
    rows = db_session.execute(select(RefreshToken)).scalars().all()
    assert len(rows) == 2
    assert rows[0].family_id == rows[1].family_id
    revoked_count = sum(1 for r in rows if r.revoked_at is not None)
    assert revoked_count == 1

    # Replay the revoked old refresh token -> triggers family-wide revocation!
    replay_client = TestClient(client.app)
    replay_res = replay_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_refresh},
    )
    assert replay_res.status_code == 401
    assert replay_res.json()["error"]["code"] == "refresh_token_reused"

    # Now even the newer refresh token is revoked because the family was compromised.
    db_session.expire_all()
    after_reuse = db_session.execute(select(RefreshToken)).scalars().all()
    assert all(r.revoked_at is not None for r in after_reuse)


def test_cookie_mutation_requires_csrf_header(client: TestClient, db_session: Session) -> None:
    _ = db_session
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "csrf@example.com", "full_name": "Jamie Kim", "password": VALID_PASSWORD},
    )
    assert reg.status_code == 201

    # Missing X-CSRF-Token header must fail on state-changing cookie-auth requests
    blocked = client.post("/api/v1/workspaces", json={"name": "Blocked Workspace"})
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "csrf_verification_failed"

    # Matching header succeeds
    allowed = client.post(
        "/api/v1/workspaces",
        json={"name": "Allowed Workspace"},
        headers=csrf_headers(client),
    )
    assert allowed.status_code == 201


def test_logout_revokes_family_and_clears_session(client: TestClient, db_session: Session) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "logout@example.com", "full_name": "Nora Hayes", "password": VALID_PASSWORD},
    )
    assert reg.status_code == 201
    saved_refresh = client.cookies.get("ft_refresh_token")

    logout_res = client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    assert logout_res.status_code == 200
    assert logout_res.json()["status"] == "logged_out"

    # Refresh token row is revoked in PostgreSQL
    db_session.expire_all()
    token_row = db_session.execute(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(saved_refresh or ""))
    ).scalar_one()
    assert token_row.revoked_at is not None

    # Subsequent /me is unauthorized
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 401


def test_auth_rate_limiting_returns_429(client: TestClient, db_session: Session) -> None:
    _ = db_session
    settings = get_settings()
    auth_rate_limiter.reset()
    original_limit = settings.auth_rate_limit_attempts
    settings.auth_rate_limit_attempts = 2
    try:
        for _ in range(2):
            res = client.post(
                "/api/v1/auth/login",
                json={"email": "burst@example.com", "password": "BadPassword!1"},
            )
            assert res.status_code == 401
        throttled = client.post(
            "/api/v1/auth/login",
            json={"email": "burst@example.com", "password": "BadPassword!1"},
        )
        assert throttled.status_code == 429
        assert "Retry-After" in throttled.headers
    finally:
        settings.auth_rate_limit_attempts = original_limit
