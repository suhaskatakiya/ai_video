"""SQLAlchemy ORM model for Products with verified facts and approved ad claims."""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.modules.assets.models import MediaAsset
    from app.modules.brands.models import Brand


class ProductStatus(StrEnum):
    """Lifecycle status of a product in the catalog."""

    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class Product(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Product catalog record grounding authentic video variations and ad copy."""

    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("brand_id", "sku", name="uq_products_brand_sku"),
        CheckConstraint("status IN ('draft', 'active', 'archived')", name="ck_products_status"),
        CheckConstraint(
            "current_price IS NULL OR current_price >= 0",
            name="ck_products_price_non_negative",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    brand_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("brands.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    sku: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    product_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    current_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    verified_facts: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    approved_claims: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    prohibited_claims: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=ProductStatus.DRAFT.value, index=True, nullable=False
    )

    brand: Mapped[Brand] = relationship(back_populates="products", foreign_keys=[brand_id])
    media_assets: Mapped[list[MediaAsset]] = relationship(
        back_populates="product",
        foreign_keys="MediaAsset.product_id",
    )
