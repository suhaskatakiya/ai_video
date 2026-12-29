from fastapi import APIRouter

from app.core.config import get_settings
from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/ai", tags=["AI Creative"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_ai_status() -> ModuleStatusResponse:
    settings = get_settings()
    credential_note = "configured" if settings.is_gemini_configured else "not configured"
    return ModuleStatusResponse(
        module="ai",
        planned_phase="Phase 4",
        summary=(
            f"Google Gemini API adapter for grounded opening hooks, captions, and CTAs "
            f"(GEMINI_API_KEY currently {credential_note})."
        ),
        capabilities=[
            "creative_brief_analysis",
            "opening_hook_variations",
            "caption_copywriting",
            "cta_variants",
            "unsupported_claim_guardrail",
        ],
    )
