from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import WorkspaceContext, get_current_workspace, require_workspace_role
from app.core.storage import ObjectStorageProvider, get_storage_provider
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.assets.models import MediaType, UploadStatus
from app.modules.assets.schemas import (
    DownloadUrlResponse,
    MediaAssetResponse,
    UploadCompleteRequest,
    UploadInitRequest,
    UploadInitResponse,
)
from app.modules.assets.service import AssetService
from app.modules.workspaces.models import WorkspaceRole

router = APIRouter(prefix="/assets", tags=["Assets"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_assets_status(settings: Settings = Depends(get_settings)) -> ModuleStatusResponse:
    storage_state = "configured" if settings.is_s3_configured else "not configured"
    return ModuleStatusResponse(
        module="assets",
        status="active",
        planned_phase="Phase 3",
        summary=(
            "Direct-to-S3 presigned uploads, magic-byte & SHA-256 verification, "
            f"and usage-rights tracking (S3 storage currently {storage_state})."
        ),
        capabilities=[
            "presigned_upload_init",
            "upload_completion_verification",
            "media_library_filtering",
            "presigned_download_url",
            "safe_delete",
        ],
    )


@router.post(
    "/upload-init",
    response_model=UploadInitResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Initiate direct-to-S3 media upload (OWNER/ADMIN/EDITOR)",
)
async def init_upload(
    payload: UploadInitRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> UploadInitResponse:
    return AssetService.init_upload(
        db,
        workspace_id=context.workspace.id,
        payload=payload,
        storage=storage,
        settings=settings,
    )


@router.post(
    "/{asset_id}/complete",
    response_model=MediaAssetResponse,
    summary="Verify uploaded object existence, size, magic bytes, and SHA-256",
)
async def complete_upload(
    asset_id: UUID,
    payload: UploadCompleteRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> MediaAssetResponse:
    return AssetService.complete_upload(
        db,
        workspace_id=context.workspace.id,
        asset_id=asset_id,
        payload=payload,
        storage=storage,
        settings=settings,
    )


@router.get("", response_model=list[MediaAssetResponse], summary="List workspace media assets")
async def list_assets(
    brand_id: UUID | None = Query(default=None),
    product_id: UUID | None = Query(default=None),
    media_type: MediaType | None = Query(default=None),
    upload_status: UploadStatus | None = Query(default=None),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> list[MediaAssetResponse]:
    return AssetService.list_assets(
        db,
        workspace_id=context.workspace.id,
        storage=storage,
        settings=settings,
        brand_id=brand_id,
        product_id=product_id,
        media_type=media_type,
        upload_status=upload_status,
    )


@router.get("/{asset_id}", response_model=MediaAssetResponse, summary="Get media asset metadata")
async def get_asset(
    asset_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> MediaAssetResponse:
    return AssetService.get_asset(
        db,
        workspace_id=context.workspace.id,
        asset_id=asset_id,
        storage=storage,
        settings=settings,
    )


@router.get(
    "/{asset_id}/download-url",
    response_model=DownloadUrlResponse,
    summary="Generate short-lived presigned download URL",
)
async def get_asset_download_url(
    asset_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> DownloadUrlResponse:
    return AssetService.get_download_url(
        db,
        workspace_id=context.workspace.id,
        asset_id=asset_id,
        storage=storage,
        settings=settings,
    )


@router.delete(
    "/{asset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Safely delete a media asset and its remote object (OWNER/ADMIN)",
)
async def delete_asset(
    asset_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
) -> Response:
    AssetService.delete_asset(
        db, workspace_id=context.workspace.id, asset_id=asset_id, storage=storage
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
