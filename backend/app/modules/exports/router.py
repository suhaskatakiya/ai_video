from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import WorkspaceContext, get_current_workspace
from app.core.storage import ObjectStorageProvider, get_storage_provider
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.exports.schemas import (
    ExportDownloadResponse,
    ExportRecordResponse,
    ExportStatsResponse,
)
from app.modules.exports.service import ExportService

router = APIRouter(prefix="/exports", tags=["Exports"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_exports_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="exports",
        status="active",
        planned_phase="Phase 6",
        summary=(
            "Captioned MP4 delivery, presigned download URLs, and append-only monthly "
            "export usage ledger (12 exports/month on Starter)."
        ),
        capabilities=[
            "export_listing_and_filtering",
            "presigned_mp4_downloads",
            "append_only_usage_ledger",
            "dashboard_export_stats",
        ],
    )


@router.get("/stats", response_model=ExportStatsResponse, summary="Get real workspace export stats")
async def get_export_stats(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> ExportStatsResponse:
    return ExportService.get_stats(db, workspace=context.workspace)


@router.get("", response_model=list[ExportRecordResponse], summary="List completed MP4 exports")
async def list_exports(
    brand_id: UUID | None = Query(default=None),
    product_id: UUID | None = Query(default=None),
    aspect_ratio: str | None = Query(default=None),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> list[ExportRecordResponse]:
    return ExportService.list_exports(
        db,
        workspace_id=context.workspace.id,
        storage=storage,
        settings=settings,
        brand_id=brand_id,
        product_id=product_id,
        aspect_ratio=aspect_ratio,
    )


@router.get("/{export_id}", response_model=ExportRecordResponse, summary="Get export details")
async def get_export(
    export_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> ExportRecordResponse:
    return ExportService.get_export(
        db,
        workspace_id=context.workspace.id,
        export_id=export_id,
        storage=storage,
        settings=settings,
    )


@router.get(
    "/{export_id}/download",
    response_model=ExportDownloadResponse,
    summary="Generate short-lived presigned MP4 download URL",
)
async def get_export_download(
    export_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> ExportDownloadResponse:
    return ExportService.get_download_url(
        db,
        workspace_id=context.workspace.id,
        export_id=export_id,
        storage=storage,
        settings=settings,
    )
