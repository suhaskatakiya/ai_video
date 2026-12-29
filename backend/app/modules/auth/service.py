"""Authentication domain service with Argon2id hashing, JWT, rotation, and reuse detection."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    generate_csrf_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_dummy_password,
    verify_password,
)
from app.modules.auth.models import RefreshToken
from app.modules.auth.schemas import LoginRequest, RegisterRequest
from app.modules.users.models import User
from app.modules.workspaces.schemas import WorkspaceCreateRequest
from app.modules.workspaces.service import WorkspaceService


@dataclass(frozen=True)
class IssuedTokenBundle:
    """Internal token bundle set on HttpOnly cookies (never logged or stored raw)."""

    access_token: str
    access_token_expires_at: datetime
    refresh_token: str
    refresh_token_expires_at: datetime
    csrf_token: str
    family_id: UUID


class AuthService:
    """Coordinates user registration, authentication, token lifecycle, and logout."""

    @staticmethod
    def _issue_token_bundle(
        db: Session,
        *,
        user_id: UUID,
        settings: Settings,
        family_id: UUID | None = None,
    ) -> IssuedTokenBundle:
        access_token, access_expires = create_access_token(user_id=user_id, settings=settings)
        raw_refresh, refresh_hash = generate_refresh_token()
        refresh_expires = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)
        token_family = family_id or uuid4()

        db.add(
            RefreshToken(
                user_id=user_id,
                token_hash=refresh_hash,
                family_id=token_family,
                expires_at=refresh_expires,
            )
        )
        db.flush()

        return IssuedTokenBundle(
            access_token=access_token,
            access_token_expires_at=access_expires,
            refresh_token=raw_refresh,
            refresh_token_expires_at=refresh_expires,
            csrf_token=generate_csrf_token(),
            family_id=token_family,
        )

    @staticmethod
    def register(
        db: Session,
        *,
        payload: RegisterRequest,
        settings: Settings,
    ) -> tuple[User, IssuedTokenBundle]:
        existing = db.execute(select(User.id).where(User.email == payload.email)).first()
        if existing:
            raise ConflictError(
                "An account with this email already exists.",
                details={"field": "email"},
            )

        user = User(
            email=payload.email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            is_active=True,
            email_verified=False,
        )
        db.add(user)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise ConflictError(
                "An account with this email already exists.",
                details={"field": "email"},
            ) from exc

        default_ws_name = payload.workspace_name or f"{payload.full_name.split()[0]}'s Workspace"
        WorkspaceService.create_workspace(
            db,
            owner=user,
            payload=WorkspaceCreateRequest(name=default_ws_name[:120]),
            commit=False,
        )

        tokens = AuthService._issue_token_bundle(db, user_id=user.id, settings=settings)
        db.commit()
        db.refresh(user)
        return user, tokens

    @staticmethod
    def login(
        db: Session,
        *,
        payload: LoginRequest,
        settings: Settings,
    ) -> tuple[User, IssuedTokenBundle]:
        user = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()

        if user is None:
            verify_dummy_password(payload.password)
            raise UnauthorizedError(
                "Invalid email or password.",
                error_code="invalid_credentials",
            )

        if not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError(
                "Invalid email or password.",
                error_code="invalid_credentials",
            )

        if not user.is_active:
            raise UnauthorizedError(
                "Invalid email or password.",
                error_code="invalid_credentials",
            )

        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(payload.password)
            db.add(user)

        tokens = AuthService._issue_token_bundle(db, user_id=user.id, settings=settings)
        db.commit()
        db.refresh(user)
        return user, tokens

    @staticmethod
    def revoke_family(db: Session, *, family_id: UUID) -> None:
        """Revoke all unrevoked refresh tokens belonging to the given family."""
        now = datetime.now(UTC)
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    @staticmethod
    def refresh(
        db: Session,
        *,
        raw_refresh_token: str,
        settings: Settings,
    ) -> tuple[User, IssuedTokenBundle]:
        token_digest = hash_token(raw_refresh_token)
        record = (
            db.execute(
                select(RefreshToken)
                .where(RefreshToken.token_hash == token_digest)
                .with_for_update()
            )
            .scalar_one_or_none()
        )

        if record is None:
            raise UnauthorizedError("Invalid refresh token.", error_code="invalid_refresh_token")

        now = datetime.now(UTC)

        # Reuse detection: presenting an already-revoked token compromises the entire family.
        if record.revoked_at is not None:
            AuthService.revoke_family(db, family_id=record.family_id)
            db.commit()
            raise UnauthorizedError(
                "Refresh token reuse detected. Session has been revoked.",
                error_code="refresh_token_reused",
            )

        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)

        if expires_at <= now:
            record.revoked_at = now
            db.add(record)
            db.commit()
            raise UnauthorizedError(
                "Refresh token has expired.",
                error_code="refresh_token_expired",
            )

        user = db.get(User, record.user_id)
        if user is None or not user.is_active:
            AuthService.revoke_family(db, family_id=record.family_id)
            db.commit()
            raise UnauthorizedError("Account is inactive.", error_code="invalid_account")

        # Rotate: revoke current token and issue a fresh token in the same family.
        record.revoked_at = now
        db.add(record)

        new_bundle = AuthService._issue_token_bundle(
            db,
            user_id=user.id,
            settings=settings,
            family_id=record.family_id,
        )
        db.commit()
        db.refresh(user)
        return user, new_bundle

    @staticmethod
    def logout(db: Session, *, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        token_digest = hash_token(raw_refresh_token)
        record = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_digest)
        ).scalar_one_or_none()
        if record is not None:
            AuthService.revoke_family(db, family_id=record.family_id)
            db.commit()
