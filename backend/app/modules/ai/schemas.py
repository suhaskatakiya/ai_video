"""Pydantic schemas for grounded AI creative generation (expanded in Phase 4)."""

from pydantic import BaseModel, Field


class GroundedVariationRequest(BaseModel):
    product_name: str
    verified_facts: list[str] = Field(
        default_factory=list,
        description=(
            "Only facts listed here may be referenced in generated hooks, captions, or CTAs."
        ),
    )
    prohibited_claims: list[str] = Field(default_factory=list)
    opening_hook_count: int = Field(default=3, ge=1, le=10)
