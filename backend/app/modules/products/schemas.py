"""Pydantic schemas for Products, structured verified facts, and approved ad claims."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validation import validate_currency_code, validate_http_url
from app.modules.products.models import ProductStatus


def _clean_claims(values: list[str] | None) -> list[str]:
    if values is None:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = raw.strip()
        if not item:
            continue
        key = item.lower()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


class VerifiedFact(BaseModel):
    """Structured merchant-verified fact grounding future creative generation."""

    label: str = Field(..., min_length=1, max_length=120)
    value: str = Field(..., min_length=1, max_length=500)
    source_note: str | None = Field(default=None, max_length=300)

    @field_validator("label", "value")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned


class ProductCreateRequest(BaseModel):
    brand_id: UUID
    sku: str = Field(..., min_length=1, max_length=80)
    name: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    product_url: str | None = None
    category: str | None = Field(default=None, max_length=120)
    current_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: str = "USD"
    verified_facts: list[VerifiedFact] = Field(default_factory=list)
    approved_claims: list[str] = Field(default_factory=list)
    prohibited_claims: list[str] = Field(default_factory=list)
    status: ProductStatus = ProductStatus.DRAFT

    @field_validator("sku", "name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("product_url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        return validate_http_url(value)

    @field_validator("currency")
    @classmethod
    def check_currency(cls, value: str) -> str:
        return validate_currency_code(value)

    @field_validator("approved_claims", "prohibited_claims")
    @classmethod
    def check_claims(cls, value: list[str]) -> list[str]:
        return _clean_claims(value)


class ProductUpdateRequest(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=80)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    product_url: str | None = None
    category: str | None = Field(default=None, max_length=120)
    current_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: str | None = None
    verified_facts: list[VerifiedFact] | None = None
    approved_claims: list[str] | None = None
    prohibited_claims: list[str] | None = None
    status: ProductStatus | None = None

    @field_validator("sku", "name")
    @classmethod
    def strip_opt_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("product_url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        return validate_http_url(value)

    @field_validator("currency")
    @classmethod
    def check_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_currency_code(value)

    @field_validator("approved_claims", "prohibited_claims")
    @classmethod
    def check_claims(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_claims(value)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    brand_id: UUID
    brand_name: str | None = None
    sku: str
    name: str
    description: str | None
    product_url: str | None
    category: str | None
    current_price: Decimal | None
    currency: str
    verified_facts: list[VerifiedFact]
    approved_claims: list[str]
    prohibited_claims: list[str]
    status: ProductStatus
    asset_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProductSummary(BaseModel):
    id: UUID
    brand_id: UUID
    sku: str
    name: str
    status: ProductStatus
