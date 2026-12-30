"""Pydantic schemas for completed MP4 exports, downloads, and dashboard stats."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ExportRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    brand_id: UUID
    brand_name: str | None = None
    product_id: UUID
    product_name: str | None = None
    creative_brief_id: UUID
    brief_title: str | None = None
    variation_id: UUID
    variation_hook: str | None = None
    variation_index: int | None = None
    approval_item_id: UUID
    source_media_id: UUID
    render_job_id: UUID
    output_media_id: UUID
    export_format: str
    aspect_ratio: str
    width: int
    height: int
    file_size: int
    duration_seconds: float
    sha256_checksum: str
    billing_period_month: str
    preview_url: str | None = None
    created_at: datetime


class ExportDownloadResponse(BaseModel):
    export_id: UUID
    download_url: str
    expires_in_seconds: int
    filename: str


class ExportStatsResponse(BaseModel):
    total_exports: int
    exports_this_month: int
    monthly_limit: int | None
    remaining_quota: int | None
    queued_jobs: int
    processing_jobs: int
    failed_jobs: int
    billing_period_month: str
