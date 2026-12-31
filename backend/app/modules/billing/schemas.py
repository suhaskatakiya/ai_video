"""Pydantic schemas for subscription plans, Stripe checkout, portal, and entitlements."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class PlanDefinition(BaseModel):
    code: Literal["starter", "agency"]
    name: str
    availability: Literal["initial_offer", "coming_soon"]
    brands_limit: int | None = Field(default=None, description="null indicates unlimited/TBD tier.")
    monthly_captioned_exports: int | None = None
    monthly_creative_briefs: int | None = None
    approval_queues: int
    highlights: list[str] = Field(default_factory=list)


class PlanCatalogResponse(BaseModel):
    plans: list[PlanDefinition]


class UsageBreakdown(BaseModel):
    billing_period_month: str
    brands_used: int
    brands_limit: int | None
    briefs_used: int
    briefs_limit: int | None
    approval_queues_used: int
    approval_queues_limit: int
    exports_used: int
    exports_limit: int | None


class SubscriptionSummary(BaseModel):
    id: UUID
    workspace_id: UUID
    plan_code: str
    status: str
    billing_interval: str | None
    current_period_start: datetime | None
    current_period_end: datetime | None
    cancel_at_period_end: bool
    canceled_at: datetime | None
    entitlement_state: Literal["active", "grace_period", "payment_required", "free_fallback"]
    updated_at: datetime


class BillingSummaryResponse(BaseModel):
    workspace_id: UUID
    current_plan: str
    workspace_status: str
    stripe_configured: bool
    stripe_webhook_configured: bool
    starter_price_configured: bool
    agency_price_configured: bool
    has_billing_customer: bool
    entitlement_state: Literal["active", "grace_period", "payment_required", "default_plan"]
    entitlement_notice: str | None = None
    subscription: SubscriptionSummary | None
    usage: UsageBreakdown
    available_plans: list[PlanDefinition]


class CreateCheckoutRequest(BaseModel):
    plan_code: Literal["starter", "agency"]


class CheckoutSessionResponse(BaseModel):
    session_id: str
    checkout_url: str
    plan_code: Literal["starter", "agency"]


class PortalSessionResponse(BaseModel):
    portal_url: str


class WebhookAckResponse(BaseModel):
    received: bool
    event_id: str
    event_type: str
    status: Literal["processed", "duplicate", "ignored"]
    summary: str | None = None
