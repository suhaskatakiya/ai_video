"""Cryptographic security utilities: Argon2id hashing, JWT access tokens, and opaque tokens."""

import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError, UnauthorizedError

# OWASP-aligned Argon2id parameters
_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Pre-computed dummy hash to equalize timing on unknown email login attempts
_DUMMY_HASH = _password_hasher.hash("FrameTestDummyPassword!999")

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128


@dataclass(frozen=True)
class AccessTokenClaims:
    """Verified claims extracted from a JWT access token."""

    user_id: UUID
    jti: str
    issued_at: datetime
    expires_at: datetime


def validate_password_strength(password: str) -> None:
    """Enforce strong password rules with clear, actionable messages."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters long.")
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"Password must be at most {PASSWORD_MAX_LENGTH} characters long.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not re.search(r"\d", password):
        raise ValueError("Password must include at least one number.")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValueError("Password must include at least one special character.")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify plaintext password against an Argon2id hash in constant time."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(password: str) -> None:
    """Perform a dummy Argon2id check to reduce user-enumeration timing signals."""
    verify_password(password, _DUMMY_HASH)


def password_needs_rehash(password_hash: str) -> bool:
    """Return True if stored hash parameters are outdated."""
    return _password_hasher.check_needs_rehash(password_hash)


def _require_jwt_secret(settings: Settings) -> str:
    secret = settings.jwt_secret_key.strip()
    if len(secret) < 32:
        raise ExternalServiceUnavailableError(
            "auth_jwt",
            "JWT_SECRET_KEY must be configured with at least 32 characters.",
        )
    return secret


def create_access_token(*, user_id: UUID, settings: Settings) -> tuple[str, datetime]:
    """Issue a short-lived signed JWT access token."""
    secret = _require_jwt_secret(settings)
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": str(uuid4()),
        "iss": settings.jwt_issuer,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)
    return token, expires_at


def decode_access_token(token: str, *, settings: Settings) -> AccessTokenClaims:
    """Verify signature, expiration, issuer, and token type of a JWT access token."""
    secret = _require_jwt_secret(settings)
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            options={"require": ["sub", "jti", "iss", "exp", "iat", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Access token has expired.", error_code="token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid access token.", error_code="invalid_token") from exc

    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type.", error_code="invalid_token")

    try:
        user_id = UUID(str(payload["sub"]))
    except ValueError as exc:
        raise UnauthorizedError("Invalid token subject.", error_code="invalid_token") from exc

    return AccessTokenClaims(
        user_id=user_id,
        jti=str(payload["jti"]),
        issued_at=datetime.fromtimestamp(int(payload["iat"]), tz=UTC),
        expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
    )


def generate_refresh_token() -> tuple[str, str]:
    """Generate a high-entropy opaque refresh token and its SHA-256 hex digest."""
    raw_token = secrets.token_urlsafe(48)
    return raw_token, hash_token(raw_token)


def hash_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest for safe database storage of opaque tokens."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a cryptographically random CSRF double-submit token."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(cookie_token: str | None, header_token: str | None) -> bool:
    """Constant-time double-submit CSRF comparison."""
    if not cookie_token or not header_token:
        return False
    return secrets.compare_digest(cookie_token, header_token)
