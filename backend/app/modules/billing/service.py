"""Billing domain service holding static commercial offer definitions."""

from app.modules.billing.schemas import PlanCatalogResponse, PlanDefinition


class BillingService:
    """Provides commercial tier metadata; Stripe checkout wiring ships in Phase 7."""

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
