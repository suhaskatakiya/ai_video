from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/video-rendering", tags=["Video Rendering"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_video_rendering_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="video_rendering",
        planned_phase="Phase 6",
        summary=(
            "Job orchestration contract for Remotion composition rendering and FFmpeg MP4 "
            "post-processing across 9:16, 1:1, 4:5, and 16:9 aspect ratios."
        ),
        capabilities=[
            "render_manifest_builder",
            "preserve_original_demo_track",
            "hook_caption_cta_composition",
            "multi_aspect_ratio_export",
        ],
    )
