"""Pydantic schemas for render jobs, immutable manifests, and export quota reporting."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.video_rendering.models import RenderJobStatus

AspectRatio = Literal["9:16", "4:5", "1:1", "16:9"]

ASPECT_RATIO_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "4:5": (1080, 1350),
    "1:1": (1080, 1080),
    "16:9": (1920, 1080),
}


class CreateRenderJobRequest(BaseModel):
    approval_item_id: UUID
    variation_id: UUID
    source_media_id: UUID
    aspect_ratio: AspectRatio = "9:16"
    fit_mode: Literal["cover", "contain"] = "cover"
    preserve_original_audio: bool = True
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=120)


class RenderQuotaResponse(BaseModel):
    plan: str
    billing_period_month: str
    used: int
    limit: int | None
    remaining: int | None
    total_completed_exports: int = 0


class RenderJobResponse(BaseModel):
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
    approval_item_id: UUID
    source_media_id: UUID
    output_media_id: UUID | None
    requested_by_user_id: UUID | None
    idempotency_key: str | None
    status: RenderJobStatus
    aspect_ratio: AspectRatio
    source_checksum: str
    output_checksum: str | None
    progress: int
    attempts: int
    max_attempts: int
    billing_period_month: str
    error_code: str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    render_manifest: dict[str, Any] | None = None
