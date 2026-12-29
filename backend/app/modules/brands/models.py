"""SQLAlchemy ORM model for tenant-scoped Brands."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.modules.assets.models import MediaAsset
    from app.modules.products.models import Product


class Brand(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Customer brand identity, visual kit, and advertising claim guardrails."""

    __tablename__ = "brands"
    __table_args__ = (UniqueConstraint("workspace_id", "slug", name="uq_brands_workspace_slug"),)

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(140), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    website_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    logo_asset_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "media_assets.id",
            name="fk_brands_logo_asset_id",
            ondelete="SET NULL",
            use_alter=True,
        ),
        nullable=True,
    )
    primary_color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    secondary_color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    tone_of_voice: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_audience: Mapped[str | None] = mapped_column(Text, nullable=True)
    prohibited_claims: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    brand_guidelines: Mapped[str | None] = mapped_column(Text, nullable=True)

    products: Mapped[list[Product]] = relationship(
        back_populates="brand",
        foreign_keys="Product.brand_id",
    )
    media_assets: Mapped[list[MediaAsset]] = relationship(
        back_populates="brand",
        foreign_keys="MediaAsset.brand_id",
    )
