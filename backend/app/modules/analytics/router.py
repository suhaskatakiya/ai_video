from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_analytics_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="analytics",
        planned_phase="Phase 7",
        summary=(
            "Performance comparison across opening hook, caption, and CTA variations "
            "once ad campaign metrics are connected or imported."
        ),
        capabilities=[
            "hook_hold_rate_comparison",
            "ctr_and_roas_tracking",
            "csv_ad_report_import",
            "variation_winner_summary",
        ],
    )
