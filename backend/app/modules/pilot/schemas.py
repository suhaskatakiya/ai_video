"""Pydantic schemas for real-backend onboarding, pilot metrics, and feedback."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.pilot.models import FeedbackCategory


class OnboardingStep(BaseModel):
    step_number: int
    key: str
    title: str
    why: str
    href: str
    completed: bool
    count: int = 0


class OnboardingProgressResponse(BaseModel):
    workspace_id: UUID
    completed_steps: int
    total_steps: int
    progress_percent: int
    next_step_key: str | None
    steps: list[OnboardingStep]


class PilotMetricsResponse(BaseModel):
    workspace_id: UUID
    workspace_created_at: datetime
    workspace_activated: bool
    time_to_first_generation_seconds: int | None
    time_to_first_approval_seconds: int | None
    time_to_first_export_seconds: int | None
    second_creative_test_initiated: bool
    second_product_added: bool
    repeat_usage_within_30_days: bool
    distinct_active_days_30d: int


class CreateFeedbackRequest(BaseModel):
    category: FeedbackCategory
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)
    product_id: UUID | None = None
    creative_brief_id: UUID | None = None
    export_record_id: UUID | None = None


class FeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    category: str
    rating: int
    comment: str
    product_id: UUID | None
    creative_brief_id: UUID | None
    export_record_id: UUID | None
    created_at: datetime
