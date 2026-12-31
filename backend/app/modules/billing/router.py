from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import WorkspaceContext, get_current_workspace, require_workspace_role
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.billing.schemas import (
    BillingSummaryResponse,
    CheckoutSessionResponse,
    CreateCheckoutRequest,
    PlanCatalogResponse,
    PortalSessionResponse,
    WebhookAckResponse,
)
from app.modules.billing.service import BillingService
from app.modules.billing.stripe_client import StripeProvider, get_stripe_provider
from app.modules.workspaces.models import WorkspaceRole

router = APIRouter(prefix="/billing", tags=["Billing"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_billing_status(settings: Settings = Depends(get_settings)) -> ModuleStatusResponse:
    stripe_state = "configured" if settings.is_billing_configured else "awaiting_stripe_keys"
    return ModuleStatusResponse(
        module="billing",
        status="active",
        planned_phase="Phase 7",
        summary=(
            f"Stripe subscription billing and entitlement synchronization ({stripe_state}). "
            "Starter and Agency limits remain strictly enforced on the backend."
        ),
        capabilities=[
            "stripe_checkout",
            "stripe_customer_portal",
            "idempotent_subscription_webhooks",
            "out_of_order_event_protection",
            "entitlement_synchronization",
        ],
    )


@router.get("/plans", response_model=PlanCatalogResponse)
async def list_commercial_plans() -> PlanCatalogResponse:
    """Return the documented FrameTest AI commercial offer definitions."""
    return BillingService.get_plan_catalog()


@router.get(
    "/summary",
    response_model=BillingSummaryResponse,
    summary="Get workspace plan, Stripe subscription status, and live usage",
)
async def get_billing_summary(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BillingSummaryResponse:
    return BillingService.get_billing_summary(
        db, workspace=context.workspace, settings=settings
    )


@router.post(
    "/checkout",
    response_model=CheckoutSessionResponse,
    summary="Create a Stripe Checkout session (OWNER/ADMIN only)",
)
async def create_checkout(
    payload: CreateCheckoutRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
    stripe_provider: StripeProvider = Depends(get_stripe_provider),
    settings: Settings = Depends(get_settings),
) -> CheckoutSessionResponse:
    return BillingService.create_checkout_session(
        db,
        workspace=context.workspace,
        user=context.user,
        plan_code=payload.plan_code,
        stripe_provider=stripe_provider,
        settings=settings,
    )


@router.post(
    "/portal",
    response_model=PortalSessionResponse,
    summary="Create a Stripe Customer Portal session (OWNER/ADMIN only)",
)
async def create_portal(
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
    stripe_provider: StripeProvider = Depends(get_stripe_provider),
    settings: Settings = Depends(get_settings),
) -> PortalSessionResponse:
    return BillingService.create_portal_session(
        db,
        workspace=context.workspace,
        stripe_provider=stripe_provider,
        settings=settings,
    )


@router.post(
    "/webhook",
    response_model=WebhookAckResponse,
    summary="Authoritative Stripe webhook endpoint (signature verified & idempotent)",
)
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
    db: Session = Depends(get_db),
    stripe_provider: StripeProvider = Depends(get_stripe_provider),
    settings: Settings = Depends(get_settings),
) -> WebhookAckResponse:
    payload = await request.body()
    return BillingService.process_webhook(
        db,
        payload=payload,
        sig_header=stripe_signature,
        stripe_provider=stripe_provider,
        settings=settings,
    )
