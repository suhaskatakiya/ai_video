"""Pydantic schemas mirroring the Remotion render manifest contract."""

from typing import Literal

from pydantic import BaseModel, Field

AspectRatio = Literal["9:16", "1:1", "4:5", "16:9"]


class RenderManifest(BaseModel):
    """Canonical payload sent from backend to video-engine starting in Phase 6."""

    job_id: str
    workspace_id: str
    source_demo_asset_key: str = Field(
        ...,
        description="Immutable S3 key of the original product demonstration clip.",
    )
    opening_hook_text: str
    cta_text: str
    aspect_ratio: AspectRatio = "9:16"
    preserve_original_audio: bool = True
