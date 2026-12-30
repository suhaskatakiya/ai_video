from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import WorkspaceContext, get_current_workspace, require_workspace_role
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.ai.models import BriefStatus
from app.modules.ai.provider import CreativeAIProvider, get_creative_ai_provider
from app.modules.ai.schemas import (
    AdVariationResponse,
    AIGenerationRunResponse,
    BriefQuotaResponse,
    CreativeBriefCreateRequest,
    CreativeBriefResponse,
    CreativeBriefUpdateRequest,
    GenerateVariationsResultResponse,
)
from app.modules.ai.service import CreativeBriefService
from app.modules.workspaces.models import WorkspaceRole

router = APIRouter(prefix="/ai", tags=["AI Creative"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_ai_status(settings: Settings = Depends(get_settings)) -> ModuleStatusResponse:
    credential_note = "configured" if settings.is_gemini_configured else "not configured"
    return ModuleStatusResponse(
        module="ai",
        status="active",
        planned_phase="Phase 4",
        summary=(
            f"Google Gemini API adapter for grounded opening hooks, captions, and CTAs "
            f"(GEMINI_API_KEY currently {credential_note})."
        ),
        capabilities=[
            "creative_brief_crud",
            "starter_monthly_quota_lock",
            "gemini_structured_generation",
            "deterministic_claim_validation",
            "prompt_injection_guardrails",
            "generation_audit_history",
        ],
    )


@router.get("/quota", response_model=BriefQuotaResponse, summary="Get monthly brief quota status")
async def get_brief_quota(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> BriefQuotaResponse:
    return CreativeBriefService.get_quota(db, workspace=context.workspace)


@router.post(
    "/briefs",
    response_model=CreativeBriefResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a creative brief (OWNER/ADMIN/EDITOR; Starter limit 3/month)",
)
async def create_brief(
    payload: CreativeBriefCreateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> CreativeBriefResponse:
    return CreativeBriefService.create_brief(
        db, workspace=context.workspace, user=context.user, payload=payload
    )


@router.get("/briefs", response_model=list[CreativeBriefResponse], summary="List creative briefs")
async def list_briefs(
    brand_id: UUID | None = Query(default=None),
    product_id: UUID | None = Query(default=None),
    brief_status: BriefStatus | None = Query(default=None, alias="status"),
    billing_period_month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[CreativeBriefResponse]:
    return CreativeBriefService.list_briefs(
        db,
        workspace_id=context.workspace.id,
        brand_id=brand_id,
        product_id=product_id,
        status=brief_status,
        billing_period_month=billing_period_month,
    )


@router.get(
    "/briefs/{brief_id}",
    response_model=CreativeBriefResponse,
    summary="Get creative brief details and active variations",
)
async def get_brief(
    brief_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> CreativeBriefResponse:
    return CreativeBriefService.get_brief(db, workspace_id=context.workspace.id, brief_id=brief_id)


@router.patch(
    "/briefs/{brief_id}",
    response_model=CreativeBriefResponse,
    summary="Update a creative brief (OWNER/ADMIN/EDITOR)",
)
async def update_brief(
    brief_id: UUID,
    payload: CreativeBriefUpdateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> CreativeBriefResponse:
    return CreativeBriefService.update_brief(
        db, workspace_id=context.workspace.id, brief_id=brief_id, payload=payload
    )


@router.delete(
    "/briefs/{brief_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a creative brief and its generation history (OWNER/ADMIN)",
)
async def delete_brief(
    brief_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> Response:
    CreativeBriefService.delete_brief(db, workspace_id=context.workspace.id, brief_id=brief_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/briefs/{brief_id}/generate",
    response_model=GenerateVariationsResultResponse,
    summary="Generate or regenerate 3 grounded ad opening variations",
)
async def generate_variations(
    brief_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
    provider: CreativeAIProvider = Depends(get_creative_ai_provider),
) -> GenerateVariationsResultResponse:
    return await CreativeBriefService.generate_variations(
        db,
        workspace_id=context.workspace.id,
        brief_id=brief_id,
        user=context.user,
        provider=provider,
    )


@router.get(
    "/briefs/{brief_id}/runs",
    response_model=list[AIGenerationRunResponse],
    summary="Get generation run audit history for a creative brief",
)
async def list_brief_runs(
    brief_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[AIGenerationRunResponse]:
    return CreativeBriefService.list_runs(db, workspace_id=context.workspace.id, brief_id=brief_id)


@router.get(
    "/briefs/{brief_id}/variations",
    response_model=list[AdVariationResponse],
    summary="Get ad variations for a creative brief",
)
async def list_brief_variations(
    brief_id: UUID,
    include_history: bool = Query(default=False),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[AdVariationResponse]:
    return CreativeBriefService.list_variations(
        db,
        workspace_id=context.workspace.id,
        brief_id=brief_id,
        include_history=include_history,
    )
