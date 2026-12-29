"""Pydantic schemas for uploaded media assets (expanded in Phase 3)."""

from pydantic import BaseModel


class MediaAssetMetadata(BaseModel):
    id: str
    object_key: str
    content_type: str
    duration_seconds: float | None = None
    width: int | None = None
    height: int | None = None
