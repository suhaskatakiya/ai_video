from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/approvals", tags=["Approvals"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_approvals_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="approvals",
        planned_phase="Phase 5",
        summary=(
            "Review and sign-off queues for ad variations (1 queue on Starter plan; "
            "5 separate approval queues designed for the future Agency plan)."
        ),
        capabilities=[
            "approval_queues",
            "frame_timestamp_comments",
            "authenticity_checklist",
            "approve_or_request_changes",
        ],
    )
