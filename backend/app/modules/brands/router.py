from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import WorkspaceContext, get_current_workspace, require_workspace_role
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.brands.schemas import (
    BrandCreateRequest,
    BrandListResponse,
    BrandResponse,
    BrandUpdateRequest,
)
from app.modules.brands.service import BrandService
from app.modules.workspaces.models import WorkspaceRole

router = APIRouter(prefix="/brands", tags=["Brands"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_brands_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="brands",
        status="active",
        planned_phase="Phase 3",
        summary="Brand identity, tone-of-voice rules, visual kit, and claim guardrails.",
        capabilities=["create_brand", "list_brands", "update_brand", "safe_delete_brand"],
    )


@router.post(
    "",
    response_model=BrandResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a brand (OWNER/ADMIN; enforces Starter 1-brand limit)",
)
async def create_brand(
    payload: BrandCreateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> BrandResponse:
    return BrandService.create_brand(db, workspace=context.workspace, payload=payload)


@router.get("", response_model=BrandListResponse, summary="List workspace brands")
async def list_brands(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> BrandListResponse:
    return BrandService.list_brands(db, workspace=context.workspace)


@router.get("/{brand_id}", response_model=BrandResponse, summary="Get brand details")
async def get_brand(
    brand_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> BrandResponse:
    return BrandService.get_brand(db, workspace=context.workspace, brand_id=brand_id)


@router.patch(
    "/{brand_id}",
    response_model=BrandResponse,
    summary="Update brand (OWNER/ADMIN required)",
)
async def update_brand(
    brand_id: UUID,
    payload: BrandUpdateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> BrandResponse:
    return BrandService.update_brand(
        db, workspace=context.workspace, brand_id=brand_id, payload=payload
    )


@router.delete(
    "/{brand_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Safely delete a brand with no dependent records (OWNER/ADMIN)",
)
async def delete_brand(
    brand_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> Response:
    BrandService.delete_brand(db, workspace=context.workspace, brand_id=brand_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
