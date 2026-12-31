"""Billing domain service: plan catalog, Stripe checkout, portal, webhooks, and entitlements."""

import logging
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

import stripe
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import (
    AppException,
    ConflictError,
    ExternalServiceUnavailableError,
    NotFoundError,
)
from app.modules.ai.models import CreativeBrief
from app.modules.approvals.models import ApprovalQueue
from app.modules.billing.models import (
    BillingCustomer,
    StripeWebhookEvent,
    Subscription,
    SubscriptionStatus,
    WebhookProcessingStatus,
)
from app.modules.billing.schemas import (
    BillingSummaryResponse,
    CheckoutSessionResponse,
    PlanCatalogResponse,
    PlanDefinition,
    PortalSessionResponse,
    SubscriptionSummary,
    UsageBreakdown,
    WebhookAckResponse,
)
from app.modules.billing.stripe_client import StripeProvider
from app.modules.brands.models import Brand
from app.modules.exports.models import UsageLedgerEntry
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspacePlan

logger = logging.getLogger(__name__)

# Statuses that actively grant the paid subscription's plan_code
PAID_ENTITLEMENT_STATUSES = {
    SubscriptionStatus.ACTIVE.value,
    SubscriptionStatus.TRIALING.value,
}
# Statuses that still keep data intact and preserve current plan during retry window
GRACE_PERIOD_STATUSES = {SubscriptionStatus.PAST_DUE.value}
# Statuses that revert effective plan back to 'starter' without deleting customer data
FALLBACK_STARTER_STATUSES = {
    SubscriptionStatus.CANCELED.value,
    SubscriptionStatus.UNPAID.value,
    SubscriptionStatus.INCOMPLETE_EXPIRED.value,
    SubscriptionStatus.PAUSED.value,
}
SUPPORTED_WEBHOOK_EVENTS = {
    "checkout.session.completed",
    "customer.subscription.created",
    "customer.subscription.updated",
    "customer.subscription.deleted",
    "invoice.paid",
    "invoice.payment_failed",
}


def _epoch_to_utc(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    try:
        return datetime.fromtimestamp(float(value), tz=UTC)
    except (TypeError, ValueError, OSError):
        return None


def _current_billing_month() -> str:
    return datetime.now(UTC).strftime("%Y-%m")


def _extract_price_and_interval(sub_obj: dict[str, Any]) -> tuple[str | None, str | None]:
    items = (sub_obj.get("items") or {}).get("data") or []
    if not items:
        return None, None
    first = items[0] or {}
    price = first.get("price") or {}
    price_id = str(price.get("id")) if price.get("id") else None
    recurring = price.get("recurring") or {}
    interval = str(recurring.get("interval")) if recurring.get("interval") else None
    if interval not in {"month", "year", None}:
        interval = None
    return price_id, interval


def _entitlement_state_for_status(
    status: str | None,
) -> tuple[Literal["active", "grace_period", "payment_required", "default_plan"], str | None]:
    if status is None:
        return "default_plan", None
    if status in PAID_ENTITLEMENT_STATUSES:
        return "active", None
    if status in GRACE_PERIOD_STATUSES:
        return (
            "grace_period",
            "Last invoice payment failed. Access remains active during Stripe retry window; "
            "please update your payment method in the billing portal.",
        )
    if status == SubscriptionStatus.UNPAID.value:
        return (
            "payment_required",
            "Subscription is unpaid. Workspace entitlements have reverted to Starter limits; "
            "all existing brands, projects, and exports are preserved.",
        )
    if status in FALLBACK_STARTER_STATUSES:
        return (
            "payment_required",
            "Subscription is no longer active. Effective entitlements reverted to Starter limits; "
            "no customer data was deleted.",
        )
    return "default_plan", None


class BillingService:
    """Provides commercial tier metadata, Stripe checkout/portal, and webhook synchronization."""

    @staticmethod
    def get_plan_catalog() -> PlanCatalogResponse:
        return PlanCatalogResponse(
            plans=[
                PlanDefinition(
                    code="starter",
                    name="Brand Starter",
                    availability="initial_offer",
                    brands_limit=1,
                    monthly_captioned_exports=12,
                    monthly_creative_briefs=3,
                    approval_queues=1,
                    highlights=[
                        "1 brand per subscription",
                        "12 captioned MP4 exports per month",
                        "3 product creative briefs per month",
                        "Multiple opening hook, caption & CTA variations per demo",
                        "Original product demonstration preserved authentically",
                    ],
                ),
                PlanDefinition(
                    code="agency",
                    name="Agency",
                    availability="coming_soon",
                    brands_limit=None,
                    monthly_captioned_exports=None,
                    monthly_creative_briefs=None,
                    approval_queues=5,
                    highlights=[
                        "5 separate approval queues",
                        "Designed for multi-brand creative teams",
                        "Isolated client review workflows",
                    ],
                ),
            ]
        )

    @staticmethod
    def get_plan_definition(plan_code: str) -> PlanDefinition:
        catalog = BillingService.get_plan_catalog()
        for plan in catalog.plans:
            if plan.code == plan_code:
                return plan
        return catalog.plans[0]

    @staticmethod
    def compute_usage(db: Session, *, workspace: Workspace) -> UsageBreakdown:
        month = _current_billing_month()
        plan_def = BillingService.get_plan_definition(workspace.plan)

        brands_used = int(
            db.execute(
                select(func.count(Brand.id)).where(Brand.workspace_id == workspace.id)
            ).scalar_one()
            or 0
        )
        briefs_used = int(
            db.execute(
                select(func.count(CreativeBrief.id)).where(
                    CreativeBrief.workspace_id == workspace.id,
                    CreativeBrief.billing_period_month == month,
                )
            ).scalar_one()
            or 0
        )
        queues_used = int(
            db.execute(
                select(func.count(ApprovalQueue.id)).where(
                    ApprovalQueue.workspace_id == workspace.id
                )
            ).scalar_one()
            or 0
        )
        exports_used = max(
            0,
            int(
                db.execute(
                    select(func.coalesce(func.sum(UsageLedgerEntry.quantity), 0)).where(
                        UsageLedgerEntry.workspace_id == workspace.id,
                        UsageLedgerEntry.billing_period_month == month,
                    )
                ).scalar_one()
                or 0
            ),
        )
        return UsageBreakdown(
            billing_period_month=month,
            brands_used=brands_used,
            brands_limit=plan_def.brands_limit,
            briefs_used=briefs_used,
            briefs_limit=plan_def.monthly_creative_briefs,
            approval_queues_used=queues_used,
            approval_queues_limit=plan_def.approval_queues,
            exports_used=exports_used,
            exports_limit=plan_def.monthly_captioned_exports,
        )

    @staticmethod
    def get_billing_summary(
        db: Session, *, workspace: Workspace, settings: Settings
    ) -> BillingSummaryResponse:
        customer = db.execute(
            select(BillingCustomer).where(BillingCustomer.workspace_id == workspace.id)
        ).scalar_one_or_none()
        sub = db.execute(
            select(Subscription).where(Subscription.workspace_id == workspace.id)
        ).scalar_one_or_none()

        entitlement_state, notice = _entitlement_state_for_status(sub.status if sub else None)
        sub_summary: SubscriptionSummary | None = None
        if sub is not None:
            sub_ent: Literal["active", "grace_period", "payment_required", "free_fallback"]
            if entitlement_state == "active":
                sub_ent = "active"
            elif entitlement_state == "grace_period":
                sub_ent = "grace_period"
            elif entitlement_state == "payment_required":
                sub_ent = "payment_required"
            else:
                sub_ent = "free_fallback"

            sub_summary = SubscriptionSummary(
                id=sub.id,
                workspace_id=sub.workspace_id,
                plan_code=sub.plan_code,
                status=sub.status,
                billing_interval=sub.billing_interval,
                current_period_start=sub.current_period_start,
                current_period_end=sub.current_period_end,
                cancel_at_period_end=sub.cancel_at_period_end,
                canceled_at=sub.canceled_at,
                entitlement_state=sub_ent,
                updated_at=sub.updated_at,
            )

        return BillingSummaryResponse(
            workspace_id=workspace.id,
            current_plan=workspace.plan,
            workspace_status=workspace.status,
            stripe_configured=settings.is_billing_configured,
            stripe_webhook_configured=settings.is_stripe_webhook_configured,
            starter_price_configured=bool(settings.price_id_for_plan("starter")),
            agency_price_configured=bool(settings.price_id_for_plan("agency")),
            has_billing_customer=customer is not None,
            entitlement_state=entitlement_state,
            entitlement_notice=notice,
            subscription=sub_summary,
            usage=BillingService.compute_usage(db, workspace=workspace),
            available_plans=BillingService.get_plan_catalog().plans,
        )

    @staticmethod
    def _get_or_create_customer(
        db: Session,
        *,
        workspace: Workspace,
        user: User,
        stripe_provider: StripeProvider,
    ) -> BillingCustomer:
        existing = db.execute(
            select(BillingCustomer).where(BillingCustomer.workspace_id == workspace.id)
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        remote = stripe_provider.create_customer(
            email=user.email,
            name=workspace.name,
            metadata={"workspace_id": str(workspace.id), "workspace_slug": workspace.slug},
        )
        customer_id = str(remote.get("id") or "")
        if not customer_id:
            raise ExternalServiceUnavailableError(
                "billing_stripe", "Stripe did not return a customer identifier."
            )
        record = BillingCustomer(
            workspace_id=workspace.id,
            stripe_customer_id=customer_id,
            billing_email=user.email,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def create_checkout_session(
        db: Session,
        *,
        workspace: Workspace,
        user: User,
        plan_code: Literal["starter", "agency"],
        stripe_provider: StripeProvider,
        settings: Settings,
    ) -> CheckoutSessionResponse:
        if not stripe_provider.is_configured():
            raise ExternalServiceUnavailableError(
                "billing_stripe",
                "Stripe API credentials are not configured. Set STRIPE_SECRET_KEY first.",
            )

        price_id = settings.price_id_for_plan(plan_code)
        if not price_id:
            raise AppException(
                f"Stripe Price ID for plan '{plan_code}' is not configured on the server.",
                status_code=503,
                error_code="stripe_price_not_configured",
                details={"plan_code": plan_code},
            )

        # Lock workspace row to prevent duplicate concurrent checkout creation
        locked_ws = db.execute(
            select(Workspace).where(Workspace.id == workspace.id).with_for_update()
        ).scalar_one()

        existing_sub = db.execute(
            select(Subscription).where(Subscription.workspace_id == locked_ws.id)
        ).scalar_one_or_none()
        if (
            existing_sub is not None
            and existing_sub.status in {
                SubscriptionStatus.ACTIVE.value,
                SubscriptionStatus.TRIALING.value,
                SubscriptionStatus.PAST_DUE.value,
            }
        ):
            raise ConflictError(
                "This workspace already has an active Stripe subscription. "
                "Use the Billing Portal to change plans or manage payment details."
            )

        customer = BillingService._get_or_create_customer(
            db, workspace=locked_ws, user=user, stripe_provider=stripe_provider
        )
        metadata = {
            "workspace_id": str(locked_ws.id),
            "plan_code": plan_code,
        }
        idem_key = f"checkout-{locked_ws.id}-{plan_code}-{_current_billing_month()}"
        session_obj = stripe_provider.create_checkout_session(
            customer_id=customer.stripe_customer_id,
            price_id=price_id,
            success_url=settings.stripe_checkout_success_url,
            cancel_url=settings.stripe_checkout_cancel_url,
            metadata=metadata,
            idempotency_key=idem_key,
        )
        session_id = str(session_obj.get("id") or "")
        checkout_url = str(session_obj.get("url") or "")
        if not session_id or not checkout_url:
            raise ExternalServiceUnavailableError(
                "billing_stripe", "Stripe Checkout did not return a valid session URL."
            )
        return CheckoutSessionResponse(
            session_id=session_id,
            checkout_url=checkout_url,
            plan_code=plan_code,
        )

    @staticmethod
    def create_portal_session(
        db: Session,
        *,
        workspace: Workspace,
        stripe_provider: StripeProvider,
        settings: Settings,
    ) -> PortalSessionResponse:
        if not stripe_provider.is_configured():
            raise ExternalServiceUnavailableError(
                "billing_stripe",
                "Stripe API credentials are not configured. Set STRIPE_SECRET_KEY first.",
            )
        customer = db.execute(
            select(BillingCustomer).where(BillingCustomer.workspace_id == workspace.id)
        ).scalar_one_or_none()
        if customer is None:
            raise NotFoundError(
                "No Stripe billing customer exists for this workspace yet. "
                "Start a subscription checkout first."
            )
        portal = stripe_provider.create_portal_session(
            customer_id=customer.stripe_customer_id,
            return_url=settings.stripe_portal_return_url,
        )
        url = str(portal.get("url") or "")
        if not url:
            raise ExternalServiceUnavailableError(
                "billing_stripe", "Stripe did not return a Billing Portal URL."
            )
        return PortalSessionResponse(portal_url=url)

    @staticmethod
    def _resolve_workspace_from_object(
        db: Session, *, data_object: dict[str, Any]
    ) -> tuple[Workspace | None, BillingCustomer | None]:
        customer_id = str(data_object.get("customer") or "").strip() or None
        billing_customer: BillingCustomer | None = None
        if customer_id:
            billing_customer = db.execute(
                select(BillingCustomer).where(BillingCustomer.stripe_customer_id == customer_id)
            ).scalar_one_or_none()
            if billing_customer is not None:
                ws = db.get(Workspace, billing_customer.workspace_id)
                return ws, billing_customer

        metadata = data_object.get("metadata") or {}
        raw_ws_id = metadata.get("workspace_id")
        if raw_ws_id:
            try:
                ws_uuid = UUID(str(raw_ws_id))
                ws = db.get(Workspace, ws_uuid)
                return ws, billing_customer
            except ValueError:
                return None, billing_customer

        sub_id = str(data_object.get("id") or data_object.get("subscription") or "").strip()
        if sub_id:
            sub = db.execute(
                select(Subscription).where(Subscription.stripe_subscription_id == sub_id)
            ).scalar_one_or_none()
            if sub is not None:
                return db.get(Workspace, sub.workspace_id), billing_customer

        return None, billing_customer

    @staticmethod
    def _sync_subscription_state(
        db: Session,
        *,
        workspace: Workspace,
        billing_customer: BillingCustomer | None,
        sub_obj: dict[str, Any],
        event_id: str,
        event_created_at: datetime | None,
        settings: Settings,
        fallback_plan_code: str | None = None,
    ) -> str:
        sub_id = str(sub_obj.get("id") or "")
        customer_id = str(sub_obj.get("customer") or "")
        status = str(sub_obj.get("status") or SubscriptionStatus.INCOMPLETE.value)
        price_id, interval = _extract_price_and_interval(sub_obj)
        metadata = sub_obj.get("metadata") or {}
        plan_code = (
            settings.plan_code_for_price_id(price_id)
            or (
                str(metadata.get("plan_code"))
                if metadata.get("plan_code") in {"starter", "agency"}
                else None
            )
            or (fallback_plan_code if fallback_plan_code in {"starter", "agency"} else None)
            or workspace.plan
        )

        # Ensure billing_customer record exists for reliable future lookups
        if billing_customer is None and customer_id:
            billing_customer = db.execute(
                select(BillingCustomer).where(BillingCustomer.stripe_customer_id == customer_id)
            ).scalar_one_or_none()
            if billing_customer is None:
                billing_customer = BillingCustomer(
                    workspace_id=workspace.id,
                    stripe_customer_id=customer_id,
                    billing_email=None,
                )
                db.add(billing_customer)
                db.flush()

        existing = db.execute(
            select(Subscription).where(Subscription.workspace_id == workspace.id).with_for_update()
        ).scalar_one_or_none()

        # Out-of-order event protection: never overwrite newer subscription state with older event
        if (
            existing is not None
            and existing.last_event_created_at is not None
            and event_created_at is not None
            and event_created_at < existing.last_event_created_at
        ):
            return (
                f"Ignored out-of-order event {event_id} "
                f"(event={event_created_at.isoformat()} "
                f"< last={existing.last_event_created_at.isoformat()})."
            )

        if existing is None:
            existing = Subscription(
                workspace_id=workspace.id,
                billing_customer_id=billing_customer.id if billing_customer else None,
                stripe_customer_id=customer_id,
                stripe_subscription_id=sub_id,
                stripe_price_id=price_id,
                plan_code=plan_code,
                status=status,
                billing_interval=interval,
                current_period_start=_epoch_to_utc(sub_obj.get("current_period_start")),
                current_period_end=_epoch_to_utc(sub_obj.get("current_period_end")),
                cancel_at_period_end=bool(sub_obj.get("cancel_at_period_end", False)),
                canceled_at=_epoch_to_utc(sub_obj.get("canceled_at")),
                last_event_created_at=event_created_at,
                last_event_id=event_id,
            )
            db.add(existing)
        else:
            existing.billing_customer_id = (
                billing_customer.id if billing_customer else existing.billing_customer_id
            )
            if customer_id:
                existing.stripe_customer_id = customer_id
            if sub_id:
                existing.stripe_subscription_id = sub_id
            if price_id:
                existing.stripe_price_id = price_id
            existing.plan_code = plan_code
            existing.status = status
            if interval:
                existing.billing_interval = interval
            existing.current_period_start = _epoch_to_utc(sub_obj.get("current_period_start"))
            existing.current_period_end = _epoch_to_utc(sub_obj.get("current_period_end"))
            existing.cancel_at_period_end = bool(sub_obj.get("cancel_at_period_end", False))
            existing.canceled_at = _epoch_to_utc(sub_obj.get("canceled_at"))
            existing.last_event_created_at = event_created_at
            existing.last_event_id = event_id
            db.add(existing)

        # Apply authoritative entitlement policy without deleting customer data
        if status in PAID_ENTITLEMENT_STATUSES:
            workspace.plan = plan_code
        elif status in FALLBACK_STARTER_STATUSES:
            workspace.plan = WorkspacePlan.STARTER.value
        # 'past_due' retains current plan during Stripe's retry grace period
        db.add(workspace)
        return f"Synchronized subscription {sub_id} -> plan={workspace.plan}, status={status}."

    @staticmethod
    def process_webhook(
        db: Session,
        *,
        payload: bytes,
        sig_header: str | None,
        stripe_provider: StripeProvider,
        settings: Settings,
    ) -> WebhookAckResponse:
        webhook_secret = settings.stripe_webhook_secret.strip()
        if not webhook_secret:
            raise ExternalServiceUnavailableError(
                "billing_stripe_webhook",
                "STRIPE_WEBHOOK_SECRET is not configured on this environment.",
            )
        if not sig_header:
            raise AppException(
                "Missing Stripe-Signature header.",
                status_code=400,
                error_code="invalid_webhook_signature",
            )

        try:
            event = stripe_provider.construct_webhook_event(
                payload=payload,
                sig_header=sig_header,
                webhook_secret=webhook_secret,
            )
        except stripe.SignatureVerificationError as exc:
            raise AppException(
                "Invalid Stripe webhook signature.",
                status_code=400,
                error_code="invalid_webhook_signature",
            ) from exc
        except ValueError as exc:
            raise AppException(
                "Malformed Stripe webhook payload.",
                status_code=400,
                error_code="invalid_webhook_payload",
            ) from exc

        event_id = str(event.get("id") or "")
        event_type = str(event.get("type") or "")
        event_created_at = _epoch_to_utc(event.get("created"))
        data_object = (event.get("data") or {}).get("object") or {}

        if not event_id or not event_type:
            raise AppException(
                "Webhook event missing id or type.",
                status_code=400,
                error_code="invalid_webhook_payload",
            )

        # Idempotency check
        already = db.execute(
            select(StripeWebhookEvent).where(StripeWebhookEvent.stripe_event_id == event_id)
        ).scalar_one_or_none()
        if already is not None:
            return WebhookAckResponse(
                received=True,
                event_id=event_id,
                event_type=event_type,
                status="duplicate",
                summary="Event already processed.",
            )

        if event_type not in SUPPORTED_WEBHOOK_EVENTS:
            db.add(
                StripeWebhookEvent(
                    stripe_event_id=event_id,
                    event_type=event_type,
                    event_created_at=event_created_at,
                    processing_status=WebhookProcessingStatus.IGNORED.value,
                    summary="Unsupported event type ignored safely.",
                )
            )
            db.commit()
            return WebhookAckResponse(
                received=True,
                event_id=event_id,
                event_type=event_type,
                status="ignored",
                summary="Unsupported event type.",
            )

        workspace, billing_customer = BillingService._resolve_workspace_from_object(
            db, data_object=data_object
        )
        summary = "No matching workspace found for event."
        status_label: Literal["processed", "duplicate", "ignored"] = "ignored"
        proc_status = WebhookProcessingStatus.IGNORED.value

        if workspace is not None:
            if event_type == "checkout.session.completed":
                sub_id = str(data_object.get("subscription") or "")
                fallback_plan = (data_object.get("metadata") or {}).get("plan_code")
                if sub_id and stripe_provider.is_configured():
                    sub_obj = stripe_provider.retrieve_subscription(subscription_id=sub_id)
                    summary = BillingService._sync_subscription_state(
                        db,
                        workspace=workspace,
                        billing_customer=billing_customer,
                        sub_obj=sub_obj,
                        event_id=event_id,
                        event_created_at=event_created_at,
                        settings=settings,
                        fallback_plan_code=fallback_plan,
                    )
                    status_label = "processed"
                    proc_status = WebhookProcessingStatus.PROCESSED.value
                else:
                    summary = (
                        "Checkout completed without subscription ID; "
                        "awaiting subscription event."
                    )
            elif event_type in {
                "customer.subscription.created",
                "customer.subscription.updated",
                "customer.subscription.deleted",
            }:
                summary = BillingService._sync_subscription_state(
                    db,
                    workspace=workspace,
                    billing_customer=billing_customer,
                    sub_obj=data_object,
                    event_id=event_id,
                    event_created_at=event_created_at,
                    settings=settings,
                )
                status_label = "processed"
                proc_status = WebhookProcessingStatus.PROCESSED.value
            elif event_type == "invoice.paid":
                sub = db.execute(
                    select(Subscription).where(Subscription.workspace_id == workspace.id)
                ).scalar_one_or_none()
                if sub is not None and (
                    sub.last_event_created_at is None
                    or event_created_at is None
                    or event_created_at >= sub.last_event_created_at
                ):
                    sub.status = SubscriptionStatus.ACTIVE.value
                    sub.last_event_created_at = event_created_at
                    sub.last_event_id = event_id
                    workspace.plan = sub.plan_code
                    db.add(sub)
                    db.add(workspace)
                    summary = f"Invoice paid; restored active status on plan={sub.plan_code}."
                else:
                    summary = "Invoice paid recorded without overriding newer subscription state."
                status_label = "processed"
                proc_status = WebhookProcessingStatus.PROCESSED.value
            elif event_type == "invoice.payment_failed":
                sub = db.execute(
                    select(Subscription).where(Subscription.workspace_id == workspace.id)
                ).scalar_one_or_none()
                if sub is not None and (
                    sub.last_event_created_at is None
                    or event_created_at is None
                    or event_created_at >= sub.last_event_created_at
                ):
                    sub.status = SubscriptionStatus.PAST_DUE.value
                    sub.last_event_created_at = event_created_at
                    sub.last_event_id = event_id
                    db.add(sub)
                    summary = (
                        "Invoice payment failed; marked subscription past_due "
                        "(grace period active, no data deleted)."
                    )
                else:
                    summary = (
                        "Payment failure recorded without overriding newer subscription state."
                    )
                status_label = "processed"
                proc_status = WebhookProcessingStatus.PROCESSED.value

        db.add(
            StripeWebhookEvent(
                stripe_event_id=event_id,
                event_type=event_type,
                event_created_at=event_created_at,
                processing_status=proc_status,
                workspace_id=workspace.id if workspace else None,
                summary=summary,
            )
        )
        db.commit()
        return WebhookAckResponse(
            received=True,
            event_id=event_id,
            event_type=event_type,
            status=status_label,
            summary=summary,
        )
