from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import WorkspaceContext, get_current_workspace
from app.db.session import get_db
from app.modules.pilot.schemas import (
    CreateFeedbackRequest,
    FeedbackResponse,
    OnboardingProgressResponse,
    PilotMetricsResponse,
)
from app.modules.pilot.service import PilotService

router = APIRouter(prefix="/pilot", tags=["Pilot & Onboarding"])


@router.get(
    "/onboarding",
    response_model=OnboardingProgressResponse,
    summary="Real backend-driven 9-step founder onboarding checklist",
)
async def get_onboarding(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> OnboardingProgressResponse:
    return PilotService.get_onboarding_progress(db, workspace=context.workspace)


@router.get(
    "/metrics",
    response_model=PilotMetricsResponse,
    summary="Real database-derived pilot activation and retention metrics",
)
async def get_pilot_metrics(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> PilotMetricsResponse:
    return PilotService.get_pilot_metrics(db, workspace=context.workspace)


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit lightweight workspace-scoped product feedback",
)
async def submit_feedback(
    payload: CreateFeedbackRequest,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    return PilotService.submit_feedback(
        db,
        workspace_id=context.workspace.id,
        user=context.user,
        payload=payload,
    )


@router.get(
    "/feedback",
    response_model=list[FeedbackResponse],
    summary="List feedback submitted in this workspace",
)
async def list_feedback(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[FeedbackResponse]:
    return PilotService.list_feedback(db, workspace_id=context.workspace.id)
