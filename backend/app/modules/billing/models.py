"""SQLAlchemy ORM models for Stripe billing customers, subscriptions, and webhook idempotency."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class SubscriptionStatus(StrEnum):
    INCOMPLETE = "incomplete"
    INCOMPLETE_EXPIRED = "incomplete_expired"
    TRIALING = "trialing"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELED = "canceled"
    UNPAID = "unpaid"
    PAUSED = "paused"


class WebhookProcessingStatus(StrEnum):
    PROCESSED = "processed"
    IGNORED = "ignored"
    FAILED = "failed"


class BillingCustomer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Reliable 1:1 mapping between a tenant workspace and a Stripe Customer."""

    __tablename__ = "billing_customers"

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    stripe_customer_id: Mapped[str] = mapped_column(
        String(120), unique=True, index=True, nullable=False
    )
    billing_email: Mapped[str | None] = mapped_column(String(320), nullable=True)


class Subscription(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Authoritative Stripe-synced subscription state per workspace."""

    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint("plan_code IN ('starter', 'agency')", name="ck_subscriptions_plan_code"),
        CheckConstraint(
            "status IN ('incomplete', 'incomplete_expired', 'trialing', 'active', "
            "'past_due', 'canceled', 'unpaid', 'paused')",
            name="ck_subscriptions_status",
        ),
        CheckConstraint(
            "billing_interval IS NULL OR billing_interval IN ('month', 'year')",
            name="ck_subscriptions_interval",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    billing_customer_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("billing_customers.id", ondelete="SET NULL"),
        nullable=True,
    )
    stripe_customer_id: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    stripe_subscription_id: Mapped[str] = mapped_column(
        String(120), unique=True, index=True, nullable=False
    )
    stripe_price_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    plan_code: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    billing_interval: Mapped[str | None] = mapped_column(String(16), nullable=True, default="month")
    current_period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    current_period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canceled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Tracks authoritative Stripe event timestamp to protect against out-of-order deliveries
    last_event_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_event_id: Mapped[str | None] = mapped_column(String(120), nullable=True)


class StripeWebhookEvent(UUIDPrimaryKeyMixin, Base):
    """Idempotency ledger recording processed Stripe webhook event IDs."""

    __tablename__ = "stripe_webhook_events"
    __table_args__ = (
        CheckConstraint(
            "processing_status IN ('processed', 'ignored', 'failed')",
            name="ck_stripe_webhook_events_status",
        ),
    )

    stripe_event_id: Mapped[str] = mapped_column(
        String(120), unique=True, index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    event_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    processing_status: Mapped[str] = mapped_column(String(24), nullable=False)
    workspace_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
