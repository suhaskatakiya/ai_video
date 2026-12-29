from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import WorkspaceContext, get_current_workspace, require_workspace_role
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.products.models import ProductStatus
from app.modules.products.schemas import (
    ProductCreateRequest,
    ProductResponse,
    ProductUpdateRequest,
)
from app.modules.products.service import ProductService
from app.modules.workspaces.models import WorkspaceRole

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_products_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="products",
        status="active",
        planned_phase="Phase 3",
        summary="Product catalog with verified facts, approved claims, and brand-scoped SKUs.",
        capabilities=["create_product", "list_products_filtered", "update_product", "safe_delete"],
    )


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a product record (OWNER/ADMIN/EDITOR)",
)
async def create_product(
    payload: ProductCreateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> ProductResponse:
    return ProductService.create_product(db, workspace_id=context.workspace.id, payload=payload)


@router.get("", response_model=list[ProductResponse], summary="List and filter workspace products")
async def list_products(
    brand_id: UUID | None = Query(default=None),
    product_status: ProductStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=120),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[ProductResponse]:
    return ProductService.list_products(
        db,
        workspace_id=context.workspace.id,
        brand_id=brand_id,
        status=product_status,
        search=search,
    )


@router.get("/{product_id}", response_model=ProductResponse, summary="Get product details")
async def get_product(
    product_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> ProductResponse:
    return ProductService.get_product(db, workspace_id=context.workspace.id, product_id=product_id)


@router.patch(
    "/{product_id}",
    response_model=ProductResponse,
    summary="Update product details or approved claims (OWNER/ADMIN/EDITOR)",
)
async def update_product(
    product_id: UUID,
    payload: ProductUpdateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> ProductResponse:
    return ProductService.update_product(
        db,
        workspace_id=context.workspace.id,
        product_id=product_id,
        payload=payload,
    )


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a product with no linked media assets (OWNER/ADMIN)",
)
async def delete_product(
    product_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> Response:
    ProductService.delete_product(db, workspace_id=context.workspace.id, product_id=product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
