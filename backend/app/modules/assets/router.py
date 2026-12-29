from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/assets", tags=["Assets"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_assets_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="assets",
        planned_phase="Phase 3",
        summary="Original product demonstration footage, brand logos, fonts, and media metadata.",
        capabilities=["presigned_upload", "media_validation", "metadata_extraction"],
    )
