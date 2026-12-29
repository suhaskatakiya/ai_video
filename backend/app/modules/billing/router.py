from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse
from app.modules.billing.schemas import PlanCatalogResponse
from app.modules.billing.service import BillingService

router = APIRouter(prefix="/billing", tags=["Billing"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_billing_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="billing",
        planned_phase="Phase 7",
        summary=(
            "Subscription billing and entitlement enforcement for the Starter plan and "
            "future Agency multi-queue plan."
        ),
        capabilities=[
            "stripe_checkout",
            "subscription_webhooks",
            "monthly_quota_reset",
            "agency_upgrade_path",
        ],
    )


@router.get("/plans", response_model=PlanCatalogResponse)
async def list_commercial_plans() -> PlanCatalogResponse:
    """Return the documented FrameTest AI commercial offer definitions."""
    return BillingService.get_plan_catalog()
