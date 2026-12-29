"""SQLAlchemy declarative base and reusable multi-tenant column mixins."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(UTC)


def generate_uuid() -> UUID:
    return uuid4()


class Base(DeclarativeBase):
    """Shared declarative base for all FrameTest AI ORM models."""


class UUIDPrimaryKeyMixin:
    """Native UUID primary key mixin (PostgreSQL UUID type)."""

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=generate_uuid)


class TimestampMixin:
    """Audit timestamps updated automatically on insert and update."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class TenantScopedMixin:
    """Enforces workspace ownership on tenant-scoped records."""

    workspace_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
