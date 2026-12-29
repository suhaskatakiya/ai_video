"""Pydantic schemas for Brand management and claim guardrails."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validation import validate_hex_color, validate_http_url


def _clean_string_list(values: list[str] | None) -> list[str]:
    if values is None:
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in values:
        text = item.strip()
        if not text:
            continue
        key = text.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
    return cleaned


class BrandCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    website_url: str | None = None
    primary_color: str | None = None
    secondary_color: str | None = None
    tone_of_voice: str | None = Field(default=None, max_length=1000)
    target_audience: str | None = Field(default=None, max_length=1000)
    prohibited_claims: list[str] = Field(default_factory=list)
    brand_guidelines: str | None = Field(default=None, max_length=5000)

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Brand name must be at least 2 characters long.")
        return cleaned

    @field_validator("website_url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        return validate_http_url(value)

    @field_validator("primary_color", "secondary_color")
    @classmethod
    def check_color(cls, value: str | None) -> str | None:
        return validate_hex_color(value)

    @field_validator("prohibited_claims")
    @classmethod
    def check_claims(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value)


class BrandUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    website_url: str | None = None
    logo_asset_id: UUID | None = None
    primary_color: str | None = None
    secondary_color: str | None = None
    tone_of_voice: str | None = Field(default=None, max_length=1000)
    target_audience: str | None = Field(default=None, max_length=1000)
    prohibited_claims: list[str] | None = None
    brand_guidelines: str | None = Field(default=None, max_length=5000)

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Brand name must be at least 2 characters long.")
        return cleaned

    @field_validator("website_url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        return validate_http_url(value)

    @field_validator("primary_color", "secondary_color")
    @classmethod
    def check_color(cls, value: str | None) -> str | None:
        return validate_hex_color(value)

    @field_validator("prohibited_claims")
    @classmethod
    def check_claims(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_string_list(value)


class BrandResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    slug: str
    description: str | None
    website_url: str | None
    logo_asset_id: UUID | None
    primary_color: str | None
    secondary_color: str | None
    tone_of_voice: str | None
    target_audience: str | None
    prohibited_claims: list[str]
    brand_guidelines: str | None
    product_count: int = 0
    asset_count: int = 0
    created_at: datetime
    updated_at: datetime


class BrandListResponse(BaseModel):
    items: list[BrandResponse]
    brand_limit: int | None
    brand_count: int
