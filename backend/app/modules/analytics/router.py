from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import WorkspaceContext, get_current_workspace, require_workspace_role
from app.core.storage import ObjectStorageProvider, get_storage_provider
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.analytics.schemas import (
    AnalyticsImportResponse,
    AnalyticsOverviewResponse,
    CreativeComparisonResponse,
    CsvImportRequest,
    CsvPreviewRequest,
    CsvPreviewResponse,
    MappableVariationItem,
    PaginatedVariationMetricsResponse,
    ProductAnalyticsResponse,
    VariationDetailAnalyticsResponse,
)
from app.modules.analytics.service import AnalyticsService
from app.modules.workspaces.models import WorkspaceRole

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_analytics_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="analytics",
        status="active",
        planned_phase="Phase 7",
        summary=(
            "Evidence-based creative performance analytics powered by Meta Ads Manager CSV "
            "imports, strict numeric validation, deduplication, and safe zero-denominator KPIs."
        ),
        capabilities=[
            "meta_csv_import_and_preview",
            "explicit_variation_mapping",
            "creative_hook_comparison",
            "evidence_based_insights",
            "duplicate_import_protection",
        ],
    )


@router.get(
    "/overview",
    response_model=AnalyticsOverviewResponse,
    summary="Workspace performance overview across imported snapshots",
)
async def get_overview(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    brand_id: UUID | None = Query(default=None),
    product_id: UUID | None = Query(default=None),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> AnalyticsOverviewResponse:
    return AnalyticsService.get_overview(
        db,
        workspace_id=context.workspace.id,
        start_date=start_date,
        end_date=end_date,
        brand_id=brand_id,
        product_id=product_id,
    )


@router.get(
    "/variations",
    response_model=PaginatedVariationMetricsResponse,
    summary="List paginated performance metrics grouped by creative variation",
)
async def list_variation_metrics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    brand_id: UUID | None = Query(default=None),
    product_id: UUID | None = Query(default=None),
    creative_brief_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> PaginatedVariationMetricsResponse:
    return AnalyticsService.list_variation_metrics(
        db,
        workspace_id=context.workspace.id,
        storage=storage,
        settings=settings,
        start_date=start_date,
        end_date=end_date,
        brand_id=brand_id,
        product_id=product_id,
        creative_brief_id=creative_brief_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/variations/{variation_id}",
    response_model=VariationDetailAnalyticsResponse,
    summary="Get raw snapshots and derived metrics for one variation",
)
async def get_variation_detail(
    variation_id: UUID,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> VariationDetailAnalyticsResponse:
    return AnalyticsService.get_variation_detail(
        db,
        workspace_id=context.workspace.id,
        variation_id=variation_id,
        storage=storage,
        settings=settings,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/products/{product_id}",
    response_model=ProductAnalyticsResponse,
    summary="Aggregate analytics for a single product across variations",
)
async def get_product_analytics(
    product_id: UUID,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> ProductAnalyticsResponse:
    return AnalyticsService.get_product_analytics(
        db,
        workspace_id=context.workspace.id,
        product_id=product_id,
        storage=storage,
        settings=settings,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/creative-comparison",
    response_model=CreativeComparisonResponse,
    summary="Side-by-side comparison of opening variations with evidence-based insights",
)
async def get_creative_comparison(
    product_id: UUID | None = Query(default=None),
    creative_brief_id: UUID | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
    storage: ObjectStorageProvider = Depends(get_storage_provider),
    settings: Settings = Depends(get_settings),
) -> CreativeComparisonResponse:
    return AnalyticsService.get_creative_comparison(
        db,
        workspace_id=context.workspace.id,
        storage=storage,
        settings=settings,
        product_id=product_id,
        creative_brief_id=creative_brief_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/mappable-variations",
    response_model=list[MappableVariationItem],
    summary="List workspace variations and exports for explicit CSV row mapping",
)
async def list_mappable_variations(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[MappableVariationItem]:
    return AnalyticsService.list_mappable_variations(db, workspace_id=context.workspace.id)


@router.post(
    "/imports/preview",
    response_model=CsvPreviewResponse,
    summary="Parse Meta CSV headers and suggest column mappings without persisting",
)
async def preview_csv_import(
    payload: CsvPreviewRequest,
    _context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
) -> CsvPreviewResponse:
    return AnalyticsService.preview_csv(payload)


@router.post(
    "/imports",
    response_model=AnalyticsImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Validate and import Meta Ads Manager CSV performance data",
)
async def import_meta_csv(
    payload: CsvImportRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> AnalyticsImportResponse:
    return AnalyticsService.import_meta_csv(
        db,
        workspace_id=context.workspace.id,
        user=context.user,
        payload=payload,
    )


@router.get(
    "/imports",
    response_model=list[AnalyticsImportResponse],
    summary="List workspace analytics import batches",
)
async def list_imports(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[AnalyticsImportResponse]:
    return AnalyticsService.list_imports(db, workspace_id=context.workspace.id)


@router.get(
    "/imports/{import_id}",
    response_model=AnalyticsImportResponse,
    summary="Get details and row-level errors for an import batch",
)
async def get_import_detail(
    import_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> AnalyticsImportResponse:
    return AnalyticsService.get_import(
        db, workspace_id=context.workspace.id, import_id=import_id
    )
