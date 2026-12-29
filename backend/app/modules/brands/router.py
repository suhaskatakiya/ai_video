from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/brands", tags=["Brands"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_brands_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="brands",
        planned_phase="Phase 3",
        summary="Brand identity, tone-of-voice rules, visual style tokens, and claim guardrails.",
        capabilities=["brand_profile", "visual_style_kit", "prohibited_claims_list"],
    )
