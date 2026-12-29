from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/exports", tags=["Exports"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_exports_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="exports",
        planned_phase="Phase 6",
        summary=(
            "Captioned MP4 delivery, signed download URLs, and monthly export quota "
            "ledger (12 exports/month on the initial Starter plan)."
        ),
        capabilities=[
            "export_quota_ledger",
            "mp4_download_links",
            "caption_sidecar_srt",
            "batch_export_history",
        ],
    )
