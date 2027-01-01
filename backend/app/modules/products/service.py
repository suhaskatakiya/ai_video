"""Products domain service enforcing workspace isolation, SKU uniqueness, and claim hygiene."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.modules.assets.models import MediaAsset
from app.modules.brands.service import BrandService
from app.modules.products.models import Product, ProductStatus
from app.modules.products.schemas import (
    ProductCreateRequest,
    ProductResponse,
    ProductUpdateRequest,
    VerifiedFact,
)


def _validate_claim_conflicts(approved: list[str], prohibited: list[str]) -> None:
    """Reject claims that appear simultaneously as approved and prohibited."""
    approved_set = {c.strip().lower() for c in approved}
    prohibited_set = {c.strip().lower() for c in prohibited}
    overlap = approved_set & prohibited_set
    if overlap:
        raise AppException(
            "A claim cannot be both approved and prohibited at the same time.",
            error_code="conflicting_claims",
            details={"conflicting": sorted(overlap)},
        )


def _serialize_product(db: Session, product: Product) -> ProductResponse:
    asset_count = (
        db.execute(
            select(func.count(MediaAsset.id)).where(
                MediaAsset.workspace_id == product.workspace_id,
                MediaAsset.product_id == product.id,
            )
        ).scalar_one()
        or 0
    )
    return ProductResponse(
        id=product.id,
        workspace_id=product.workspace_id,
        brand_id=product.brand_id,
        brand_name=product.brand.name if product.brand else None,
        sku=product.sku,
        name=product.name,
        description=product.description,
        product_url=product.product_url,
        category=product.category,
        current_price=product.current_price,
        currency=product.currency,
        verified_facts=[VerifiedFact.model_validate(f) for f in (product.verified_facts or [])],
        approved_claims=list(product.approved_claims or []),
        prohibited_claims=list(product.prohibited_claims or []),
        status=ProductStatus(product.status),
        asset_count=int(asset_count),
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


class ProductService:
    """Maintains authentic product records used as grounding truth for creative generation."""

    @staticmethod
    def get_product_or_404(db: Session, *, workspace_id: UUID, product_id: UUID) -> Product:
        product = db.execute(
            select(Product)
            .options(joinedload(Product.brand))
            .where(Product.id == product_id, Product.workspace_id == workspace_id)
        ).scalar_one_or_none()
        if product is None:
            raise NotFoundError("Product not found.")
        return product

    @staticmethod
    def list_products(
        db: Session,
        *,
        workspace_id: UUID,
        brand_id: UUID | None = None,
        status: ProductStatus | None = None,
        search: str | None = None,
    ) -> list[ProductResponse]:
        stmt = (
            select(Product)
            .options(joinedload(Product.brand))
            .where(Product.workspace_id == workspace_id)
        )
        if brand_id is not None:
            stmt = stmt.where(Product.brand_id == brand_id)
        if status is not None:
            stmt = stmt.where(Product.status == status.value)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Product.name.ilike(pattern),
                    Product.sku.ilike(pattern),
                    Product.category.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Product.created_at.desc())
        products = db.execute(stmt).scalars().all()
        return [_serialize_product(db, p) for p in products]

    @staticmethod
    def create_product(
        db: Session, *, workspace_id: UUID, payload: ProductCreateRequest
    ) -> ProductResponse:
        # Ensure referenced brand belongs to this exact workspace.
        brand = BrandService.get_brand_or_404(
            db, workspace_id=workspace_id, brand_id=payload.brand_id
        )
        combined_prohibited = list(payload.prohibited_claims) + list(brand.prohibited_claims or [])
        _validate_claim_conflicts(payload.approved_claims, combined_prohibited)

        existing_sku = db.execute(
            select(Product.id).where(
                Product.brand_id == brand.id,
                func.lower(Product.sku) == payload.sku.lower(),
            )
        ).first()
        if existing_sku:
            raise ConflictError(
                f"SKU '{payload.sku}' already exists for this brand.",
                details={"field": "sku"},
            )

        product = Product(
            workspace_id=workspace_id,
            brand_id=brand.id,
            sku=payload.sku,
            name=payload.name,
            description=payload.description,
            product_url=payload.product_url,
            category=payload.category,
            current_price=payload.current_price,
            currency=payload.currency,
            verified_facts=[f.model_dump() for f in payload.verified_facts],
            approved_claims=payload.approved_claims,
            prohibited_claims=payload.prohibited_claims,
            status=payload.status.value,
        )
        db.add(product)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ConflictError(
                f"SKU '{payload.sku}' already exists for this brand.",
                details={"field": "sku"},
            ) from exc

        db.refresh(product)
        return _serialize_product(db, product)

    @staticmethod
    def get_product(db: Session, *, workspace_id: UUID, product_id: UUID) -> ProductResponse:
        product = ProductService.get_product_or_404(
            db, workspace_id=workspace_id, product_id=product_id
        )
        return _serialize_product(db, product)

    @staticmethod
    def update_product(
        db: Session,
        *,
        workspace_id: UUID,
        product_id: UUID,
        payload: ProductUpdateRequest,
    ) -> ProductResponse:
        product = ProductService.get_product_or_404(
            db, workspace_id=workspace_id, product_id=product_id
        )
        updates = payload.model_dump(exclude_unset=True)

        next_approved = (
            updates["approved_claims"]
            if "approved_claims" in updates
            else list(product.approved_claims or [])
        )
        next_prohibited = (
            updates["prohibited_claims"]
            if "prohibited_claims" in updates
            else list(product.prohibited_claims or [])
        )
        brand_prohibited = list(product.brand.prohibited_claims or []) if product.brand else []
        _validate_claim_conflicts(next_approved, next_prohibited + brand_prohibited)

        if "sku" in updates and updates["sku"].lower() != product.sku.lower():
            duplicate = db.execute(
                select(Product.id).where(
                    Product.brand_id == product.brand_id,
                    func.lower(Product.sku) == updates["sku"].lower(),
                    Product.id != product.id,
                )
            ).first()
            if duplicate:
                raise ConflictError(
                    f"SKU '{updates['sku']}' already exists for this brand.",
                    details={"field": "sku"},
                )

        if "verified_facts" in updates and updates["verified_facts"] is not None:
            updates["verified_facts"] = [
                f.model_dump() if isinstance(f, VerifiedFact) else f
                for f in updates["verified_facts"]
            ]
        if "status" in updates and updates["status"] is not None:
            updates["status"] = updates["status"].value

        for field, value in updates.items():
            setattr(product, field, value)

        db.add(product)
        db.commit()
        db.refresh(product)
        return _serialize_product(db, product)

    @staticmethod
    def delete_product(db: Session, *, workspace_id: UUID, product_id: UUID) -> None:
        product = ProductService.get_product_or_404(
            db, workspace_id=workspace_id, product_id=product_id
        )
        from app.modules.ai.models import CreativeBrief
        from app.modules.analytics.models import VariationMetricSnapshot
        from app.modules.exports.models import ExportRecord
        from app.modules.video_rendering.models import RenderJob

        asset_count = int(
            db.execute(
                select(func.count(MediaAsset.id)).where(
                    MediaAsset.workspace_id == workspace_id,
                    MediaAsset.product_id == product.id,
                )
            ).scalar_one()
            or 0
        )
        brief_count = int(
            db.execute(
                select(func.count(CreativeBrief.id)).where(
                    CreativeBrief.workspace_id == workspace_id,
                    CreativeBrief.product_id == product.id,
                )
            ).scalar_one()
            or 0
        )
        render_count = int(
            db.execute(
                select(func.count(RenderJob.id)).where(
                    RenderJob.workspace_id == workspace_id,
                    RenderJob.product_id == product.id,
                )
            ).scalar_one()
            or 0
        )
        export_count = int(
            db.execute(
                select(func.count(ExportRecord.id)).where(
                    ExportRecord.workspace_id == workspace_id,
                    ExportRecord.product_id == product.id,
                )
            ).scalar_one()
            or 0
        )
        metric_count = int(
            db.execute(
                select(func.count(VariationMetricSnapshot.id)).where(
                    VariationMetricSnapshot.workspace_id == workspace_id,
                    VariationMetricSnapshot.product_id == product.id,
                )
            ).scalar_one()
            or 0
        )
        if any([asset_count, brief_count, render_count, export_count, metric_count]):
            raise ConflictError(
                "Cannot delete a product while linked media, briefs, renders, exports, "
                "or analytics records exist.",
                details={
                    "asset_count": asset_count,
                    "brief_count": brief_count,
                    "render_count": render_count,
                    "export_count": export_count,
                    "metric_count": metric_count,
                },
            )
        db.delete(product)
        db.commit()
