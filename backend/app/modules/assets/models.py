"""SQLAlchemy ORM model for immutable merchant MediaAssets and direct S3 uploads."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.modules.brands.models import Brand
    from app.modules.products.models import Product


class MediaType(StrEnum):
    """Supported asset classifications."""

    PRODUCT_DEMO_VIDEO = "product_demo_video"
    PRODUCT_PACKSHOT_IMAGE = "product_packshot_image"
    BRAND_LOGO = "brand_logo"
    SUPPORTING_ASSET = "supporting_asset"
    EXPORTED_VIDEO = "exported_video"


class UploadStatus(StrEnum):
    """Lifecycle states of a presigned direct-to-S3 upload."""

    PENDING = "pending"
    UPLOADED = "uploaded"
    FAILED = "failed"


class UsageRightsStatus(StrEnum):
    """Explicit merchant-declared usage rights status (no automated copyright claim)."""

    UNCONFIRMED = "unconfirmed"
    MERCHANT_CONFIRMED = "merchant_confirmed"


class MediaAsset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores metadata and verification checksum for uploaded brand/product media."""

    __tablename__ = "media_assets"
    __table_args__ = (
        CheckConstraint(
            "media_type IN ('product_demo_video', 'product_packshot_image', "
            "'brand_logo', 'supporting_asset', 'exported_video')",
            name="ck_media_assets_media_type",
        ),
        CheckConstraint(
            "upload_status IN ('pending', 'uploaded', 'failed')",
            name="ck_media_assets_upload_status",
        ),
        CheckConstraint(
            "usage_rights_status IN ('unconfirmed', 'merchant_confirmed')",
            name="ck_media_assets_usage_rights_status",
        ),
        CheckConstraint("file_size > 0", name="ck_media_assets_file_size_positive"),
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
    product_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    media_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    upload_status: Mapped[str] = mapped_column(
        String(20), default=UploadStatus.PENDING.value, index=True, nullable=False
    )
    usage_rights_status: Mapped[str] = mapped_column(
        String(32), default=UsageRightsStatus.UNCONFIRMED.value, nullable=False
    )
    rights_confirmation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    brand: Mapped[Brand] = relationship(back_populates="media_assets", foreign_keys=[brand_id])
    product: Mapped[Product | None] = relationship(
        back_populates="media_assets", foreign_keys=[product_id]
    )
