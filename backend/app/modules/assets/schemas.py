"""Pydantic schemas for presigned S3 upload initiation, completion, and media library records."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validation import normalize_sha256
from app.modules.assets.models import MediaType, UploadStatus, UsageRightsStatus


class UploadInitRequest(BaseModel):
    brand_id: UUID
    product_id: UUID | None = None
    filename: str = Field(..., min_length=1, max_length=255)
    content_type: str = Field(..., min_length=3, max_length=120)
    file_size: int = Field(..., gt=0)
    media_type: MediaType
    sha256_checksum: str | None = None
    rights_confirmation: bool = Field(
        ...,
        description=(
            "Merchant must explicitly confirm ownership or authorization to use this media. "
            "No automated copyright verification is performed."
        ),
    )

    @field_validator("content_type")
    @classmethod
    def normalize_mime(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("sha256_checksum")
    @classmethod
    def check_sha(cls, value: str | None) -> str | None:
        return normalize_sha256(value)


class UploadInitResponse(BaseModel):
    asset_id: UUID
    storage_key: str
    upload_url: str
    method: str = "PUT"
    headers: dict[str, str]
    expires_in_seconds: int
    upload_status: UploadStatus


class UploadCompleteRequest(BaseModel):
    sha256_checksum: str | None = None
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    duration_seconds: float | None = Field(default=None, gt=0)

    @field_validator("sha256_checksum")
    @classmethod
    def check_sha(cls, value: str | None) -> str | None:
        return normalize_sha256(value)


class MediaAssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    brand_id: UUID
    brand_name: str | None = None
    product_id: UUID | None
    product_name: str | None = None
    original_filename: str
    storage_key: str
    content_type: str
    file_size: int
    sha256_checksum: str | None
    media_type: MediaType
    width: int | None
    height: int | None
    duration_seconds: float | None
    upload_status: UploadStatus
    usage_rights_status: UsageRightsStatus
    rights_confirmation: bool
    preview_url: str | None = None
    created_at: datetime
    updated_at: datetime


class DownloadUrlResponse(BaseModel):
    asset_id: UUID
    download_url: str
    expires_in_seconds: int
