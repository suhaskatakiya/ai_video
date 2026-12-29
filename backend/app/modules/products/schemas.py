"""Pydantic schemas for products and verified product facts (expanded in Phase 3)."""

from pydantic import BaseModel, Field


class ProductSummary(BaseModel):
    id: str
    name: str
    sku: str | None = None
    verified_features: list[str] = Field(default_factory=list)
