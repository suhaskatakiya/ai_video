"""Pydantic schemas for approval queues, items, authenticity checklist, comments, and history."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.ai.models import VariationValidationStatus
from app.modules.ai.schemas import CaptionSegment, ValidationIssue
from app.modules.approvals.models import ApprovalState, CommentType


class AuthenticityChecklist(BaseModel):
    """All 6 human authenticity checks must be explicitly confirmed before approval."""

    product_matches_actual: bool = False
    claims_supported_by_facts: bool = False
    captions_accurate: bool = False
    no_invented_claims: bool = False
    brand_tone_respected: bool = False
    media_rights_confirmed: bool = False

    def all_confirmed(self) -> bool:
        return all(
            [
                self.product_matches_actual,
                self.claims_supported_by_facts,
                self.captions_accurate,
                self.no_invented_claims,
                self.brand_tone_respected,
                self.media_rights_confirmed,
            ]
        )

    def missing_items(self) -> list[str]:
        labels = {
            "product_matches_actual": "Product shown matches the actual product",
            "claims_supported_by_facts": "Advertising claims are supported by approved facts",
            "captions_accurate": "Captions accurately represent the demonstration",
            "no_invented_claims": "No invented certifications, statistics, or guarantees",
            "brand_tone_respected": "Brand tone and prohibited-claim requirements are respected",
            "media_rights_confirmed": "Product footage and media usage rights are confirmed",
        }
        return [label for field, label in labels.items() if not getattr(self, field)]


class ApprovalQueueCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    brand_id: UUID | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Queue name must be at least 2 characters long.")
        return cleaned


class ApprovalQueueUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    brand_id: UUID | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def strip_opt_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Queue name must be at least 2 characters long.")
        return cleaned


class ApprovalQueueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    brand_id: UUID | None
    brand_name: str | None = None
    name: str
    slug: str
    description: str | None
    is_active: bool
    pending_count: int = 0
    changes_requested_count: int = 0
    approved_count: int = 0
    rejected_count: int = 0
    total_count: int = 0
    created_at: datetime
    updated_at: datetime


class ApprovalQuotaResponse(BaseModel):
    plan: str
    used: int
    limit: int
    remaining: int


class ApprovalQueueListResponse(BaseModel):
    items: list[ApprovalQueueResponse]
    quota: ApprovalQuotaResponse


class SubmitVariationRequest(BaseModel):
    queue_id: UUID
    variation_id: UUID
    note: str | None = Field(default=None, max_length=1500)


class ApproveItemRequest(BaseModel):
    checklist: AuthenticityChecklist
    comment: str | None = Field(default=None, max_length=1500)
    override_blocked: bool = False
    override_reason: str | None = Field(default=None, max_length=2000)


class RequestChangesPayload(BaseModel):
    feedback: str = Field(..., min_length=3, max_length=2000)
    timestamp_seconds: float | None = Field(default=None, ge=0.0, le=600.0)

    @field_validator("feedback")
    @classmethod
    def strip_feedback(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Feedback must be at least 3 characters long.")
        return cleaned


class RejectItemPayload(BaseModel):
    reason: str = Field(..., min_length=3, max_length=2000)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Rejection reason must be at least 3 characters long.")
        return cleaned


class ResubmitItemPayload(BaseModel):
    note: str | None = Field(default=None, max_length=1500)


class ReviewCommentCreateRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=2000)
    timestamp_seconds: float | None = Field(default=None, ge=0.0, le=600.0)

    @field_validator("body")
    @classmethod
    def strip_body(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Comment cannot be empty.")
        return cleaned


class ActorSummary(BaseModel):
    id: UUID
    full_name: str
    email: str


class ReviewCommentResponse(BaseModel):
    id: UUID
    approval_item_id: UUID
    body: str
    timestamp_seconds: float | None
    comment_type: CommentType
    author: ActorSummary | None = None
    created_at: datetime


class ApprovalHistoryEventResponse(BaseModel):
    id: UUID
    approval_item_id: UUID
    action: str
    from_state: str | None
    to_state: str | None
    reason: str | None
    metadata_json: dict[str, Any]
    actor: ActorSummary | None = None
    created_at: datetime


class VariationPreview(BaseModel):
    id: UUID
    brief_id: UUID
    brief_title: str | None = None
    brand_name: str | None = None
    product_name: str | None = None
    variation_index: int
    opening_hook: str
    caption_sequence: list[CaptionSegment]
    cta: str
    creative_angle: str
    rationale: str
    claims_used: list[str]
    validation_status: VariationValidationStatus
    validation_issues: list[ValidationIssue]


class ApprovalItemResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    queue_id: UUID
    queue_name: str | None = None
    variation_id: UUID
    state: ApprovalState
    submission_count: int
    latest_feedback: str | None
    authenticity_checklist: dict[str, bool] | None
    override_used: bool
    override_reason: str | None
    submitted_by: ActorSummary | None = None
    decided_by: ActorSummary | None = None
    override_by: ActorSummary | None = None
    submitted_at: datetime
    decided_at: datetime | None
    created_at: datetime
    updated_at: datetime
    variation: VariationPreview | None = None
    comment_count: int = 0


class ApprovalItemDetailResponse(ApprovalItemResponse):
    comments: list[ReviewCommentResponse] = Field(default_factory=list)
    history: list[ApprovalHistoryEventResponse] = Field(default_factory=list)


class ApprovalHistoryResponse(BaseModel):
    item_id: UUID
    state: ApprovalState
    events: list[ApprovalHistoryEventResponse]
    comments: list[ReviewCommentResponse]
