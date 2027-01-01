"""Brands domain service enforcing tenant isolation, plan limits, and safe deletion."""

import secrets
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, QuotaExceededError
from app.core.validation import slugify_identifier
from app.modules.assets.models import MediaAsset
from app.modules.brands.models import Brand
from app.modules.brands.schemas import (
    BrandCreateRequest,
    BrandListResponse,
    BrandResponse,
    BrandUpdateRequest,
)
from app.modules.products.models import Product
from app.modules.workspaces.models import Workspace, WorkspacePlan


def get_workspace_brand_limit(workspace: Workspace) -> int | None:
    """Starter permits exactly 1 brand; Agency supports multiple brands (unlimited/TBD)."""
    if workspace.plan == WorkspacePlan.STARTER.value:
        return 1
    return None


def _generate_unique_brand_slug(db: Session, *, workspace_id: UUID, name: str) -> str:
    base = slugify_identifier(name, fallback="brand")
    candidate = base
    exists = db.execute(
        select(Brand.id).where(Brand.workspace_id == workspace_id, Brand.slug == candidate)
    ).first()
    if not exists:
        return candidate

    for _ in range(10):
        candidate = f"{base}-{secrets.token_hex(3)}"
        exists = db.execute(
            select(Brand.id).where(Brand.workspace_id == workspace_id, Brand.slug == candidate)
        ).first()
        if not exists:
            return candidate
    raise ConflictError("Could not generate a unique brand slug.")


def _serialize_brand(db: Session, brand: Brand) -> BrandResponse:
    product_count = (
        db.execute(
            select(func.count(Product.id)).where(
                Product.workspace_id == brand.workspace_id,
                Product.brand_id == brand.id,
            )
        ).scalar_one()
        or 0
    )
    asset_count = (
        db.execute(
            select(func.count(MediaAsset.id)).where(
                MediaAsset.workspace_id == brand.workspace_id,
                MediaAsset.brand_id == brand.id,
            )
        ).scalar_one()
        or 0
    )
    return BrandResponse(
        id=brand.id,
        workspace_id=brand.workspace_id,
        name=brand.name,
        slug=brand.slug,
        description=brand.description,
        website_url=brand.website_url,
        logo_asset_id=brand.logo_asset_id,
        primary_color=brand.primary_color,
        secondary_color=brand.secondary_color,
        tone_of_voice=brand.tone_of_voice,
        target_audience=brand.target_audience,
        prohibited_claims=list(brand.prohibited_claims or []),
        brand_guidelines=brand.brand_guidelines,
        product_count=int(product_count),
        asset_count=int(asset_count),
        created_at=brand.created_at,
        updated_at=brand.updated_at,
    )


class BrandService:
    """Manages brand profiles and enforces Starter/Agency brand count rules."""

    @staticmethod
    def get_brand_or_404(db: Session, *, workspace_id: UUID, brand_id: UUID) -> Brand:
        brand = db.execute(
            select(Brand).where(Brand.id == brand_id, Brand.workspace_id == workspace_id)
        ).scalar_one_or_none()
        if brand is None:
            raise NotFoundError("Brand not found.")
        return brand

    @staticmethod
    def list_brands(db: Session, *, workspace: Workspace) -> BrandListResponse:
        brands = (
            db.execute(
                select(Brand)
                .where(Brand.workspace_id == workspace.id)
                .order_by(Brand.created_at.asc())
            )
            .scalars()
            .all()
        )
        items = [_serialize_brand(db, b) for b in brands]
        return BrandListResponse(
            items=items,
            brand_limit=get_workspace_brand_limit(workspace),
            brand_count=len(items),
        )

    @staticmethod
    def create_brand(
        db: Session, *, workspace: Workspace, payload: BrandCreateRequest
    ) -> BrandResponse:
        # Lock workspace row so concurrent requests cannot exceed Starter 1-brand cap
        locked_ws = db.execute(
            select(Workspace).where(Workspace.id == workspace.id).with_for_update()
        ).scalar_one()
        limit = get_workspace_brand_limit(locked_ws)
        if limit is not None:
            current_count = (
                db.execute(
                    select(func.count(Brand.id)).where(Brand.workspace_id == locked_ws.id)
                ).scalar_one()
                or 0
            )
            if current_count >= limit:
                raise QuotaExceededError(
                    f"The {locked_ws.plan} plan permits up to {limit} brand per workspace. "
                    "Upgrade to the Agency plan for multiple brands.",
                    details={"plan": locked_ws.plan, "brand_limit": limit},
                )

        slug = _generate_unique_brand_slug(db, workspace_id=workspace.id, name=payload.name)
        brand = Brand(
            workspace_id=workspace.id,
            name=payload.name,
            slug=slug,
            description=payload.description,
            website_url=payload.website_url,
            primary_color=payload.primary_color,
            secondary_color=payload.secondary_color,
            tone_of_voice=payload.tone_of_voice,
            target_audience=payload.target_audience,
            prohibited_claims=payload.prohibited_claims,
            brand_guidelines=payload.brand_guidelines,
        )
        db.add(brand)
        db.commit()
        db.refresh(brand)
        return _serialize_brand(db, brand)

    @staticmethod
    def get_brand(db: Session, *, workspace: Workspace, brand_id: UUID) -> BrandResponse:
        brand = BrandService.get_brand_or_404(db, workspace_id=workspace.id, brand_id=brand_id)
        return _serialize_brand(db, brand)

    @staticmethod
    def update_brand(
        db: Session,
        *,
        workspace: Workspace,
        brand_id: UUID,
        payload: BrandUpdateRequest,
    ) -> BrandResponse:
        brand = BrandService.get_brand_or_404(db, workspace_id=workspace.id, brand_id=brand_id)
        updates = payload.model_dump(exclude_unset=True)

        if "logo_asset_id" in updates and updates["logo_asset_id"] is not None:
            asset = db.execute(
                select(MediaAsset).where(
                    MediaAsset.id == updates["logo_asset_id"],
                    MediaAsset.workspace_id == workspace.id,
                    MediaAsset.brand_id == brand.id,
                )
            ).scalar_one_or_none()
            if asset is None:
                raise NotFoundError("Logo asset not found in this brand.")

        for field, value in updates.items():
            setattr(brand, field, value)

        db.add(brand)
        db.commit()
        db.refresh(brand)
        return _serialize_brand(db, brand)

    @staticmethod
    def delete_brand(db: Session, *, workspace: Workspace, brand_id: UUID) -> None:
        from app.modules.ai.models import CreativeBrief
        from app.modules.analytics.models import VariationMetricSnapshot
        from app.modules.exports.models import ExportRecord
        from app.modules.video_rendering.models import RenderJob

        brand = BrandService.get_brand_or_404(db, workspace_id=workspace.id, brand_id=brand_id)
        product_count = int(
            db.execute(
                select(func.count(Product.id)).where(
                    Product.workspace_id == workspace.id, Product.brand_id == brand.id
                )
            ).scalar_one()
            or 0
        )
        asset_count = int(
            db.execute(
                select(func.count(MediaAsset.id)).where(
                    MediaAsset.workspace_id == workspace.id, MediaAsset.brand_id == brand.id
                )
            ).scalar_one()
            or 0
        )
        brief_count = int(
            db.execute(
                select(func.count(CreativeBrief.id)).where(
                    CreativeBrief.workspace_id == workspace.id, CreativeBrief.brand_id == brand.id
                )
            ).scalar_one()
            or 0
        )
        render_count = int(
            db.execute(
                select(func.count(RenderJob.id)).where(
                    RenderJob.workspace_id == workspace.id, RenderJob.brand_id == brand.id
                )
            ).scalar_one()
            or 0
        )
        export_count = int(
            db.execute(
                select(func.count(ExportRecord.id)).where(
                    ExportRecord.workspace_id == workspace.id, ExportRecord.brand_id == brand.id
                )
            ).scalar_one()
            or 0
        )
        metric_count = int(
            db.execute(
                select(func.count(VariationMetricSnapshot.id)).where(
                    VariationMetricSnapshot.workspace_id == workspace.id,
                    VariationMetricSnapshot.brand_id == brand.id,
                )
            ).scalar_one()
            or 0
        )
        if any([product_count, asset_count, brief_count, render_count, export_count, metric_count]):
            raise ConflictError(
                "Cannot delete a brand while dependent records exist. "
                "Historical products, media, briefs, renders, exports, and analytics "
                "are protected.",
                details={
                    "product_count": product_count,
                    "asset_count": asset_count,
                    "brief_count": brief_count,
                    "render_count": render_count,
                    "export_count": export_count,
                    "metric_count": metric_count,
                },
            )

        db.delete(brand)
        db.commit()
