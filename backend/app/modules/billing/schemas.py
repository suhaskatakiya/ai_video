"""Pydantic schemas for subscription plans and entitlements."""

from typing import Literal

from pydantic import BaseModel, Field


class PlanDefinition(BaseModel):
    code: Literal["starter", "agency"]
    name: str
    availability: Literal["initial_offer", "coming_soon"]
    brands_limit: int | None = Field(default=None, description="null indicates future TBD tier.")
    monthly_captioned_exports: int | None = None
    monthly_creative_briefs: int | None = None
    approval_queues: int
    highlights: list[str] = Field(default_factory=list)


class PlanCatalogResponse(BaseModel):
    plans: list[PlanDefinition]
