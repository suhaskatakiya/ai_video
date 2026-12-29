"""Pydantic schemas for brand configuration (expanded in Phase 3)."""

from pydantic import BaseModel, Field


class BrandGuidelines(BaseModel):
    brand_name: str
    tone_of_voice: str = "authentic, clear, tactile"
    prohibited_claims: list[str] = Field(default_factory=list)
