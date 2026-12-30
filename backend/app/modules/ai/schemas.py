"""Pydantic schemas for creative briefs, Gemini structured outputs, validation, and audits."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.ai.models import (
    BriefStatus,
    CreativePlatform,
    GenerationRunStatus,
    VariationValidationStatus,
)


class CaptionSegment(BaseModel):
    """Single timed caption segment inside a generated variation."""

    order: int = Field(..., ge=1, le=20)
    start_seconds: float = Field(..., ge=0.0, le=300.0)
    end_seconds: float = Field(..., gt=0.0, le=300.0)
    text: str = Field(..., min_length=1, max_length=280)

    @model_validator(mode="after")
    def ensure_time_order(self) -> "CaptionSegment":
        if self.end_seconds <= self.start_seconds:
            raise ValueError("end_seconds must be greater than start_seconds.")
        return self


class GeneratedVariationItem(BaseModel):
    """Structured schema enforced on Gemini JSON output for one ad variation."""

    opening_hook: str = Field(..., min_length=4, max_length=320)
    caption_sequence: list[CaptionSegment] = Field(..., min_length=1, max_length=12)
    cta: str = Field(..., min_length=2, max_length=200)
    creative_angle: str = Field(..., min_length=2, max_length=200)
    rationale: str = Field(..., min_length=5, max_length=800)
    claims_used: list[str] = Field(default_factory=list, max_length=20)


class GeneratedCreativePayload(BaseModel):
    """Top-level structured JSON returned by Gemini or deterministic test mock."""

    insufficient_evidence: bool = False
    evidence_gap_reason: str | None = Field(default=None, max_length=600)
    variations: list[GeneratedVariationItem] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def verify_shape(self) -> "GeneratedCreativePayload":
        if not self.insufficient_evidence and len(self.variations) != 3:
            raise ValueError(
                "AI output must contain exactly 3 distinct variations unless "
                "insufficient_evidence is true."
            )
        return self


class ValidationIssue(BaseModel):
    """Single deterministic validation finding attached to a variation."""

    severity: Literal["error", "warning"]
    code: str
    field: str
    message: str
    matched_text: str | None = None


class GroundedVariationRequest(BaseModel):
    """Canonical grounded input contract passed to CreativeAIProvider implementations."""

    product_name: str
    product_sku: str | None = None
    product_category: str | None = None
    product_description: str | None = None
    brand_name: str = ""
    brand_tone: str | None = None
    brand_guidelines: str | None = None
    target_audience: str | None = None
    campaign_objective: str = "Product awareness"
    platform: str = CreativePlatform.INSTAGRAM_REELS.value
    tone: str | None = None
    creative_angle: str | None = None
    instructions: str | None = None
    verified_facts: list[str] = Field(
        default_factory=list,
        description=(
            "Only facts listed here may be referenced in generated hooks, captions, or CTAs."
        ),
    )
    approved_claims: list[str] = Field(default_factory=list)
    prohibited_claims: list[str] = Field(default_factory=list)
    opening_hook_count: int = Field(default=3, ge=1, le=10)


class ProviderGenerationResult(BaseModel):
    """Normalized return value from any CreativeAIProvider."""

    payload: GeneratedCreativePayload
    provider: str
    model: str
    prompt_version: str
    token_usage: dict[str, Any] | None = None
    latency_ms: int = 0
    raw_output: dict[str, Any] | None = None


class CreativeBriefCreateRequest(BaseModel):
    brand_id: UUID
    product_id: UUID
    source_demo_asset_id: UUID | None = None
    title: str = Field(..., min_length=2, max_length=200)
    campaign_objective: str = Field(..., min_length=2, max_length=120)
    target_audience: str | None = Field(default=None, max_length=1000)
    platform: CreativePlatform = CreativePlatform.INSTAGRAM_REELS
    tone: str | None = Field(default=None, max_length=120)
    creative_angle: str | None = Field(default=None, max_length=200)
    instructions: str | None = Field(default=None, max_length=2000)

    @field_validator("title", "campaign_objective")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must be at least 2 characters long.")
        return cleaned


class CreativeBriefUpdateRequest(BaseModel):
    source_demo_asset_id: UUID | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)
    campaign_objective: str | None = Field(default=None, min_length=2, max_length=120)
    target_audience: str | None = Field(default=None, max_length=1000)
    platform: CreativePlatform | None = None
    tone: str | None = Field(default=None, max_length=120)
    creative_angle: str | None = Field(default=None, max_length=200)
    instructions: str | None = Field(default=None, max_length=2000)
    status: BriefStatus | None = None

    @field_validator("title", "campaign_objective")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must be at least 2 characters long.")
        return cleaned


class AdVariationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    brief_id: UUID
    generation_run_id: UUID
    variation_index: int
    opening_hook: str
    caption_sequence: list[CaptionSegment]
    cta: str
    creative_angle: str
    rationale: str
    claims_used: list[str]
    validation_status: VariationValidationStatus
    validation_issues: list[ValidationIssue]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AIGenerationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    brief_id: UUID
    triggered_by_user_id: UUID | None
    run_number: int
    provider: str
    model: str
    prompt_version: str
    status: GenerationRunStatus
    prompt_injection_flags: list[str]
    validation_summary: dict[str, Any] | None
    insufficient_evidence: bool
    error_code: str | None
    error_message: str | None
    token_usage: dict[str, Any] | None
    latency_ms: int | None
    created_at: datetime
    variations: list[AdVariationResponse] = Field(default_factory=list)


class CreativeBriefResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    brand_id: UUID
    brand_name: str | None = None
    product_id: UUID
    product_name: str | None = None
    product_sku: str | None = None
    source_demo_asset_id: UUID | None
    created_by_user_id: UUID | None
    title: str
    campaign_objective: str
    target_audience: str | None
    platform: CreativePlatform
    tone: str | None
    creative_angle: str | None
    instructions: str | None
    status: BriefStatus
    billing_period_month: str
    verified_fact_count: int = 0
    approved_claim_count: int = 0
    prohibited_claim_count: int = 0
    run_count: int = 0
    active_variations: list[AdVariationResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class BriefQuotaResponse(BaseModel):
    plan: str
    billing_period_month: str
    used: int
    limit: int | None
    remaining: int | None


class GenerateVariationsResultResponse(BaseModel):
    brief: CreativeBriefResponse
    run: AIGenerationRunResponse
    variations: list[AdVariationResponse]
