from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import WorkspaceContext, get_current_workspace, require_workspace_role
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.video_rendering.models import RenderJobStatus
from app.modules.video_rendering.runner import (
    find_browser_executable,
    find_ffmpeg_binary,
    find_ffprobe_binary,
)
from app.modules.video_rendering.schemas import (
    CreateRenderJobRequest,
    RenderJobResponse,
    RenderQuotaResponse,
)
from app.modules.video_rendering.service import VideoRenderingService
from app.modules.workspaces.models import WorkspaceRole

# Preserves legacy Phase 1 status prefix
router = APIRouter(prefix="/video-rendering", tags=["Video Rendering"])
# Phase 6 canonical render job endpoints mounted at /api/v1/renders
renders_router = APIRouter(prefix="/renders", tags=["Video Rendering"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_video_rendering_status(
    settings: Settings = Depends(get_settings),
) -> ModuleStatusResponse:
    ffmpeg_ok = bool(find_ffmpeg_binary(settings))
    ffprobe_ok = bool(find_ffprobe_binary(settings))
    browser_ok = bool(find_browser_executable(settings))
    return ModuleStatusResponse(
        module="video_rendering",
        status="active",
        planned_phase="Phase 6",
        summary=(
            f"Remotion + FFmpeg rendering engine (ffmpeg={'ready' if ffmpeg_ok else 'missing'}, "
            f"ffprobe={'ready' if ffprobe_ok else 'missing'}, "
            f"browser={'ready' if browser_ok else 'auto'})."
        ),
        capabilities=[
            "approval_gated_render_jobs",
            "immutable_render_manifest",
            "postgresql_skip_locked_worker",
            "append_only_export_quota_ledger",
            "multi_aspect_ratio_mp4_export",
        ],
    )


@renders_router.get(
    "/quota",
    response_model=RenderQuotaResponse,
    summary="Get current monthly export quota and remaining allowance",
)
async def get_render_quota(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> RenderQuotaResponse:
    return VideoRenderingService.get_quota(db, workspace=context.workspace)


@renders_router.post(
    "",
    response_model=RenderJobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Queue a render job for an approved variation (OWNER/ADMIN/EDITOR)",
)
async def create_render_job(
    payload: CreateRenderJobRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RenderJobResponse:
    return VideoRenderingService.create_render_job(
        db,
        workspace=context.workspace,
        user=context.user,
        payload=payload,
        settings=settings,
    )


@renders_router.get(
    "", response_model=list[RenderJobResponse], summary="List workspace render jobs"
)
async def list_render_jobs(
    job_status: RenderJobStatus | None = Query(default=None, alias="status"),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[RenderJobResponse]:
    return VideoRenderingService.list_jobs(
        db, workspace_id=context.workspace.id, status=job_status
    )


@renders_router.get(
    "/{job_id}",
    response_model=RenderJobResponse,
    summary="Retrieve render job status, progress, and manifest",
)
async def get_render_job(
    job_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> RenderJobResponse:
    return VideoRenderingService.get_job(db, workspace_id=context.workspace.id, job_id=job_id)


@renders_router.post(
    "/{job_id}/retry",
    response_model=RenderJobResponse,
    summary="Retry a failed render job without double-charging",
)
async def retry_render_job(
    job_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> RenderJobResponse:
    return VideoRenderingService.retry_job(db, workspace=context.workspace, job_id=job_id)


@renders_router.post(
    "/{job_id}/cancel",
    response_model=RenderJobResponse,
    summary="Cancel a queued or processing render job and release reservation",
)
async def cancel_render_job(
    job_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> RenderJobResponse:
    return VideoRenderingService.cancel_job(db, workspace=context.workspace, job_id=job_id)
