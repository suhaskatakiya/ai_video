from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import WorkspaceContext, get_current_workspace, require_workspace_role
from app.db.session import get_db
from app.modules._common import ModuleStatusResponse
from app.modules.approvals.models import ApprovalState
from app.modules.approvals.schemas import (
    ApprovalHistoryResponse,
    ApprovalItemDetailResponse,
    ApprovalItemResponse,
    ApprovalQueueCreateRequest,
    ApprovalQueueListResponse,
    ApprovalQueueResponse,
    ApprovalQueueUpdateRequest,
    ApprovalQuotaResponse,
    ApproveItemRequest,
    RejectItemPayload,
    RequestChangesPayload,
    ResubmitItemPayload,
    ReviewCommentCreateRequest,
    ReviewCommentResponse,
    SubmitVariationRequest,
)
from app.modules.approvals.service import ApprovalService
from app.modules.workspaces.models import WorkspaceRole

router = APIRouter(prefix="/approvals", tags=["Approvals"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_approvals_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="approvals",
        status="active",
        planned_phase="Phase 5",
        summary=(
            "Review and sign-off queues for ad variations (1 queue on Starter; "
            "5 separate approval queues on Agency) with authenticity checklist & audit trail."
        ),
        capabilities=[
            "approval_queues_crud",
            "concurrency_safe_queue_limits",
            "authenticity_checklist",
            "blocked_override_audit",
            "review_comments_and_history",
        ],
    )


@router.get("/quota", response_model=ApprovalQuotaResponse, summary="Get queue quota status")
async def get_queue_quota(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> ApprovalQuotaResponse:
    return ApprovalService.get_quota(db, workspace=context.workspace)


@router.post(
    "/queues",
    response_model=ApprovalQueueResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an approval queue (OWNER/ADMIN; Starter=1, Agency=5)",
)
async def create_queue(
    payload: ApprovalQueueCreateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> ApprovalQueueResponse:
    return ApprovalService.create_queue(db, workspace=context.workspace, payload=payload)


@router.get(
    "/queues",
    response_model=ApprovalQueueListResponse,
    summary="List workspace approval queues with counts",
)
async def list_queues(
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> ApprovalQueueListResponse:
    return ApprovalService.list_queues(db, workspace=context.workspace)


@router.get(
    "/queues/{queue_id}",
    response_model=ApprovalQueueResponse,
    summary="Get approval queue details",
)
async def get_queue(
    queue_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> ApprovalQueueResponse:
    return ApprovalService.get_queue(db, workspace_id=context.workspace.id, queue_id=queue_id)


@router.patch(
    "/queues/{queue_id}",
    response_model=ApprovalQueueResponse,
    summary="Update approval queue (OWNER/ADMIN)",
)
async def update_queue(
    queue_id: UUID,
    payload: ApprovalQueueUpdateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> ApprovalQueueResponse:
    return ApprovalService.update_queue(
        db, workspace_id=context.workspace.id, queue_id=queue_id, payload=payload
    )


@router.delete(
    "/queues/{queue_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Safely delete an empty approval queue (OWNER/ADMIN)",
)
async def delete_queue(
    queue_id: UUID,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> Response:
    ApprovalService.delete_queue(db, workspace_id=context.workspace.id, queue_id=queue_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/items",
    response_model=ApprovalItemDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a generated variation for review (OWNER/ADMIN/EDITOR)",
)
async def submit_variation(
    payload: SubmitVariationRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> ApprovalItemDetailResponse:
    return ApprovalService.submit_variation(
        db, workspace_id=context.workspace.id, user=context.user, payload=payload
    )


@router.get(
    "/queues/{queue_id}/items",
    response_model=list[ApprovalItemResponse],
    summary="List items inside an approval queue",
)
async def list_queue_items(
    queue_id: UUID,
    state: ApprovalState | None = Query(default=None),
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[ApprovalItemResponse]:
    return ApprovalService.list_queue_items(
        db, workspace_id=context.workspace.id, queue_id=queue_id, state=state
    )


@router.get(
    "/items/{item_id}",
    response_model=ApprovalItemDetailResponse,
    summary="Get full approval item details, comments, and history",
)
async def get_item_detail(
    item_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> ApprovalItemDetailResponse:
    return ApprovalService.get_item_detail(
        db, workspace_id=context.workspace.id, item_id=item_id
    )


@router.post(
    "/items/{item_id}/approve",
    response_model=ApprovalItemDetailResponse,
    summary="Approve an item (OWNER/ADMIN; requires authenticity checklist)",
)
async def approve_item(
    item_id: UUID,
    payload: ApproveItemRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> ApprovalItemDetailResponse:
    return ApprovalService.approve_item(
        db,
        workspace_id=context.workspace.id,
        item_id=item_id,
        user=context.user,
        role=context.role,
        payload=payload,
    )


@router.post(
    "/items/{item_id}/request-changes",
    response_model=ApprovalItemDetailResponse,
    summary="Request changes with mandatory feedback (OWNER/ADMIN)",
)
async def request_changes(
    item_id: UUID,
    payload: RequestChangesPayload,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> ApprovalItemDetailResponse:
    return ApprovalService.request_changes(
        db, workspace_id=context.workspace.id, item_id=item_id, user=context.user, payload=payload
    )


@router.post(
    "/items/{item_id}/reject",
    response_model=ApprovalItemDetailResponse,
    summary="Reject an item with mandatory reason (OWNER/ADMIN)",
)
async def reject_item(
    item_id: UUID,
    payload: RejectItemPayload,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> ApprovalItemDetailResponse:
    return ApprovalService.reject_item(
        db, workspace_id=context.workspace.id, item_id=item_id, user=context.user, payload=payload
    )


@router.post(
    "/items/{item_id}/resubmit",
    response_model=ApprovalItemDetailResponse,
    summary="Resubmit an item after changes (OWNER/ADMIN/EDITOR)",
)
async def resubmit_item(
    item_id: UUID,
    payload: ResubmitItemPayload,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> ApprovalItemDetailResponse:
    return ApprovalService.resubmit_item(
        db, workspace_id=context.workspace.id, item_id=item_id, user=context.user, payload=payload
    )


@router.post(
    "/items/{item_id}/comments",
    response_model=ReviewCommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add timestamped review comment (OWNER/ADMIN/EDITOR)",
)
async def add_comment(
    item_id: UUID,
    payload: ReviewCommentCreateRequest,
    context: WorkspaceContext = Depends(
        require_workspace_role(WorkspaceRole.OWNER, WorkspaceRole.ADMIN, WorkspaceRole.EDITOR)
    ),
    db: Session = Depends(get_db),
) -> ReviewCommentResponse:
    return ApprovalService.add_comment(
        db, workspace_id=context.workspace.id, item_id=item_id, user=context.user, payload=payload
    )


@router.get(
    "/items/{item_id}/history",
    response_model=ApprovalHistoryResponse,
    summary="Get complete chronological review history and comments",
)
async def get_item_history(
    item_id: UUID,
    context: WorkspaceContext = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> ApprovalHistoryResponse:
    return ApprovalService.get_history(db, workspace_id=context.workspace.id, item_id=item_id)
