from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_products_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="products",
        planned_phase="Phase 3",
        summary="Product catalog records with verified feature claims and linked demo footage.",
        capabilities=["crud_products", "verified_claims", "creative_brief_linkage"],
    )
