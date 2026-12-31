"""Approvals domain service enforcing queue limits, state transitions, checklist, and audit."""

import secrets
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import (
    AppException,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    QuotaExceededError,
)
from app.core.validation import slugify_identifier
from app.db.base import utc_now
from app.modules.ai.models import AdVariation, CreativeBrief, VariationValidationStatus
from app.modules.ai.schemas import CaptionSegment, ValidationIssue
from app.modules.approvals.models import (
    ApprovalHistoryEvent,
    ApprovalItem,
    ApprovalQueue,
    ApprovalState,
    CommentType,
    ReviewComment,
)
from app.modules.approvals.schemas import (
    ActorSummary,
    ApprovalHistoryEventResponse,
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
    VariationPreview,
)
from app.modules.billing.service import BillingService
from app.modules.brands.service import BrandService
from app.modules.users.models import User
from app.modules.video_rendering.fingerprint import compute_variation_creative_fingerprint
from app.modules.workspaces.models import Workspace, WorkspaceRole

# Explicit backend-enforced transition matrix
ALLOWED_TRANSITIONS: dict[ApprovalState, set[ApprovalState]] = {
    ApprovalState.PENDING_REVIEW: {
        ApprovalState.APPROVED,
        ApprovalState.CHANGES_REQUESTED,
        ApprovalState.REJECTED,
    },
    ApprovalState.CHANGES_REQUESTED: {
        ApprovalState.PENDING_REVIEW,
        ApprovalState.REJECTED,
    },
    ApprovalState.APPROVED: set(),
    ApprovalState.REJECTED: set(),
}

BLOCKED_VALIDATION_STATES = {
    VariationValidationStatus.BLOCKED.value,
    VariationValidationStatus.INSUFFICIENT_EVIDENCE.value,
}


def get_workspace_queue_limit(plan_code: str) -> int:
    """Read authoritative queue cap from BillingService (Starter=1, Agency=5)."""
    catalog = BillingService.get_plan_catalog()
    for plan in catalog.plans:
        if plan.code == plan_code:
            return plan.approval_queues
    return 1


def _actor(user: User | None) -> ActorSummary | None:
    if user is None:
        return None
    return ActorSummary(id=user.id, full_name=user.full_name, email=user.email)


def _generate_unique_queue_slug(db: Session, *, workspace_id: UUID, name: str) -> str:
    base = slugify_identifier(name, fallback="queue")
    candidate = base
    exists = db.execute(
        select(ApprovalQueue.id).where(
            ApprovalQueue.workspace_id == workspace_id,
            ApprovalQueue.slug == candidate,
        )
    ).first()
    if not exists:
        return candidate

    for _ in range(10):
        candidate = f"{base}-{secrets.token_hex(3)}"
        exists = db.execute(
            select(ApprovalQueue.id).where(
                ApprovalQueue.workspace_id == workspace_id,
                ApprovalQueue.slug == candidate,
            )
        ).first()
        if not exists:
            return candidate
    raise ConflictError("Could not generate a unique approval queue slug.")


def _queue_counts(db: Session, *, workspace_id: UUID, queue_id: UUID) -> dict[str, int]:
    rows = db.execute(
        select(ApprovalItem.state, func.count(ApprovalItem.id))
        .where(
            ApprovalItem.workspace_id == workspace_id,
            ApprovalItem.queue_id == queue_id,
        )
        .group_by(ApprovalItem.state)
    ).all()
    counts = {
        ApprovalState.PENDING_REVIEW.value: 0,
        ApprovalState.CHANGES_REQUESTED.value: 0,
        ApprovalState.APPROVED.value: 0,
        ApprovalState.REJECTED.value: 0,
    }
    for state, count in rows:
        counts[state] = int(count)
    return counts


def _serialize_queue(db: Session, queue: ApprovalQueue) -> ApprovalQueueResponse:
    counts = _queue_counts(db, workspace_id=queue.workspace_id, queue_id=queue.id)
    total = sum(counts.values())
    return ApprovalQueueResponse(
        id=queue.id,
        workspace_id=queue.workspace_id,
        brand_id=queue.brand_id,
        brand_name=queue.brand.name if queue.brand else None,
        name=queue.name,
        slug=queue.slug,
        description=queue.description,
        is_active=queue.is_active,
        pending_count=counts[ApprovalState.PENDING_REVIEW.value],
        changes_requested_count=counts[ApprovalState.CHANGES_REQUESTED.value],
        approved_count=counts[ApprovalState.APPROVED.value],
        rejected_count=counts[ApprovalState.REJECTED.value],
        total_count=total,
        created_at=queue.created_at,
        updated_at=queue.updated_at,
    )


def _serialize_variation_preview(var: AdVariation | None) -> VariationPreview | None:
    if var is None:
        return None
    brief = var.brief
    return VariationPreview(
        id=var.id,
        brief_id=var.brief_id,
        brief_title=brief.title if brief else None,
        brand_name=brief.brand.name if brief and brief.brand else None,
        product_name=brief.product.name if brief and brief.product else None,
        variation_index=var.variation_index,
        opening_hook=var.opening_hook,
        caption_sequence=[
            CaptionSegment.model_validate(seg) for seg in (var.caption_sequence or [])
        ],
        cta=var.cta,
        creative_angle=var.creative_angle,
        rationale=var.rationale,
        claims_used=list(var.claims_used or []),
        validation_status=VariationValidationStatus(var.validation_status),
        validation_issues=[
            ValidationIssue.model_validate(issue) for issue in (var.validation_issues or [])
        ],
    )


def _serialize_comment(comment: ReviewComment) -> ReviewCommentResponse:
    return ReviewCommentResponse(
        id=comment.id,
        approval_item_id=comment.approval_item_id,
        body=comment.body,
        timestamp_seconds=comment.timestamp_seconds,
        comment_type=CommentType(comment.comment_type),
        author=_actor(comment.author),
        created_at=comment.created_at,
    )


def _serialize_event(event: ApprovalHistoryEvent) -> ApprovalHistoryEventResponse:
    return ApprovalHistoryEventResponse(
        id=event.id,
        approval_item_id=event.approval_item_id,
        action=event.action,
        from_state=event.from_state,
        to_state=event.to_state,
        reason=event.reason,
        metadata_json=dict(event.metadata_json or {}),
        actor=_actor(event.actor),
        created_at=event.created_at,
    )


def _serialize_item(db: Session, item: ApprovalItem) -> ApprovalItemResponse:
    comment_count = (
        db.execute(
            select(func.count(ReviewComment.id)).where(
                ReviewComment.workspace_id == item.workspace_id,
                ReviewComment.approval_item_id == item.id,
            )
        ).scalar_one()
        or 0
    )
    return ApprovalItemResponse(
        id=item.id,
        workspace_id=item.workspace_id,
        queue_id=item.queue_id,
        queue_name=item.queue.name if item.queue else None,
        variation_id=item.variation_id,
        state=ApprovalState(item.state),
        submission_count=item.submission_count,
        latest_feedback=item.latest_feedback,
        authenticity_checklist=item.authenticity_checklist,
        override_used=item.override_used,
        override_reason=item.override_reason,
        submitted_by=_actor(item.submitted_by),
        decided_by=_actor(item.decided_by),
        override_by=_actor(item.override_by),
        submitted_at=item.submitted_at,
        decided_at=item.decided_at,
        created_at=item.created_at,
        updated_at=item.updated_at,
        variation=_serialize_variation_preview(item.variation),
        comment_count=int(comment_count),
    )


def _load_item_full(db: Session, *, workspace_id: UUID, item_id: UUID) -> ApprovalItem:
    item = (
        db.execute(
            select(ApprovalItem)
            .options(
                joinedload(ApprovalItem.queue),
                joinedload(ApprovalItem.submitted_by),
                joinedload(ApprovalItem.decided_by),
                joinedload(ApprovalItem.override_by),
                joinedload(ApprovalItem.variation)
                .joinedload(AdVariation.brief)
                .joinedload(CreativeBrief.brand),
                joinedload(ApprovalItem.variation)
                .joinedload(AdVariation.brief)
                .joinedload(CreativeBrief.product),
                joinedload(ApprovalItem.comments).joinedload(ReviewComment.author),
                joinedload(ApprovalItem.history_events).joinedload(ApprovalHistoryEvent.actor),
            )
            .where(ApprovalItem.id == item_id, ApprovalItem.workspace_id == workspace_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if item is None:
        raise NotFoundError("Approval item not found.")
    return item


def _assert_transition(current: ApprovalState, target: ApprovalState) -> None:
    if target not in ALLOWED_TRANSITIONS[current]:
        raise ConflictError(
            f"Invalid state transition from '{current.value}' to '{target.value}'.",
            details={"from_state": current.value, "to_state": target.value},
        )


def _record_event(
    db: Session,
    *,
    workspace_id: UUID,
    item_id: UUID,
    actor_id: UUID,
    action: str,
    from_state: str | None,
    to_state: str | None,
    reason: str | None = None,
    metadata: dict | None = None,
) -> None:
    db.add(
        ApprovalHistoryEvent(
            workspace_id=workspace_id,
            approval_item_id=item_id,
            actor_user_id=actor_id,
            action=action,
            from_state=from_state,
            to_state=to_state,
            reason=reason,
            metadata_json=metadata or {},
        )
    )


class ApprovalService:
    """Enforces queue caps (1 Starter / 5 Agency), workflow transitions, and audit trail."""

    @staticmethod
    def get_quota(db: Session, *, workspace: Workspace) -> ApprovalQuotaResponse:
        used = (
            db.execute(
                select(func.count(ApprovalQueue.id)).where(
                    ApprovalQueue.workspace_id == workspace.id
                )
            ).scalar_one()
            or 0
        )
        limit = get_workspace_queue_limit(workspace.plan)
        return ApprovalQuotaResponse(
            plan=workspace.plan,
            used=int(used),
            limit=limit,
            remaining=max(0, limit - int(used)),
        )

    @staticmethod
    def get_queue_or_404(db: Session, *, workspace_id: UUID, queue_id: UUID) -> ApprovalQueue:
        queue = db.execute(
            select(ApprovalQueue)
            .options(joinedload(ApprovalQueue.brand))
            .where(ApprovalQueue.id == queue_id, ApprovalQueue.workspace_id == workspace_id)
        ).scalar_one_or_none()
        if queue is None:
            raise NotFoundError("Approval queue not found.")
        return queue

    @staticmethod
    def list_queues(db: Session, *, workspace: Workspace) -> ApprovalQueueListResponse:
        queues = (
            db.execute(
                select(ApprovalQueue)
                .options(joinedload(ApprovalQueue.brand))
                .where(ApprovalQueue.workspace_id == workspace.id)
                .order_by(ApprovalQueue.created_at.asc())
            )
            .scalars()
            .all()
        )
        return ApprovalQueueListResponse(
            items=[_serialize_queue(db, q) for q in queues],
            quota=ApprovalService.get_quota(db, workspace=workspace),
        )

    @staticmethod
    def create_queue(
        db: Session, *, workspace: Workspace, payload: ApprovalQueueCreateRequest
    ) -> ApprovalQueueResponse:
        # Lock workspace row so concurrent queue creation cannot bypass Starter(1)/Agency(5).
        locked_ws = db.execute(
            select(Workspace).where(Workspace.id == workspace.id).with_for_update()
        ).scalar_one()

        limit = get_workspace_queue_limit(locked_ws.plan)
        used = (
            db.execute(
                select(func.count(ApprovalQueue.id)).where(
                    ApprovalQueue.workspace_id == locked_ws.id
                )
            ).scalar_one()
            or 0
        )
        if int(used) >= limit:
            raise QuotaExceededError(
                f"The {locked_ws.plan} plan permits up to {limit} approval "
                f"{'queue' if limit == 1 else 'queues'} per workspace.",
                details={"plan": locked_ws.plan, "limit": limit, "used": int(used)},
            )

        if payload.brand_id is not None:
            BrandService.get_brand_or_404(
                db, workspace_id=locked_ws.id, brand_id=payload.brand_id
            )

        slug = _generate_unique_queue_slug(db, workspace_id=locked_ws.id, name=payload.name)
        queue = ApprovalQueue(
            workspace_id=locked_ws.id,
            brand_id=payload.brand_id,
            name=payload.name,
            slug=slug,
            description=payload.description,
            is_active=True,
        )
        db.add(queue)
        db.commit()
        loaded = ApprovalService.get_queue_or_404(
            db, workspace_id=locked_ws.id, queue_id=queue.id
        )
        return _serialize_queue(db, loaded)

    @staticmethod
    def get_queue(
        db: Session, *, workspace_id: UUID, queue_id: UUID
    ) -> ApprovalQueueResponse:
        queue = ApprovalService.get_queue_or_404(
            db, workspace_id=workspace_id, queue_id=queue_id
        )
        return _serialize_queue(db, queue)

    @staticmethod
    def update_queue(
        db: Session,
        *,
        workspace_id: UUID,
        queue_id: UUID,
        payload: ApprovalQueueUpdateRequest,
    ) -> ApprovalQueueResponse:
        queue = ApprovalService.get_queue_or_404(
            db, workspace_id=workspace_id, queue_id=queue_id
        )
        updates = payload.model_dump(exclude_unset=True)
        if "brand_id" in updates and updates["brand_id"] is not None:
            BrandService.get_brand_or_404(
                db, workspace_id=workspace_id, brand_id=updates["brand_id"]
            )
        for field, value in updates.items():
            setattr(queue, field, value)
        db.add(queue)
        db.commit()
        loaded = ApprovalService.get_queue_or_404(
            db, workspace_id=workspace_id, queue_id=queue.id
        )
        return _serialize_queue(db, loaded)

    @staticmethod
    def delete_queue(db: Session, *, workspace_id: UUID, queue_id: UUID) -> None:
        queue = ApprovalService.get_queue_or_404(
            db, workspace_id=workspace_id, queue_id=queue_id
        )
        item_count = (
            db.execute(
                select(func.count(ApprovalItem.id)).where(
                    ApprovalItem.workspace_id == workspace_id,
                    ApprovalItem.queue_id == queue.id,
                )
            ).scalar_one()
            or 0
        )
        if int(item_count) > 0:
            raise ConflictError(
                "Cannot delete an approval queue that contains review items. "
                "Deactivate it or remove items first.",
                details={"item_count": int(item_count)},
            )
        db.delete(queue)
        db.commit()

    @staticmethod
    def submit_variation(
        db: Session,
        *,
        workspace_id: UUID,
        user: User,
        payload: SubmitVariationRequest,
    ) -> ApprovalItemDetailResponse:
        queue = ApprovalService.get_queue_or_404(
            db, workspace_id=workspace_id, queue_id=payload.queue_id
        )
        if not queue.is_active:
            raise AppException(
                "Cannot submit variations to an inactive approval queue.",
                error_code="queue_inactive",
            )

        variation = db.execute(
            select(AdVariation).where(
                AdVariation.id == payload.variation_id,
                AdVariation.workspace_id == workspace_id,
            )
        ).scalar_one_or_none()
        if variation is None:
            raise NotFoundError("Ad variation not found.")

        existing = db.execute(
            select(ApprovalItem).where(
                ApprovalItem.queue_id == queue.id,
                ApprovalItem.variation_id == variation.id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError(
                "This variation has already been submitted to the selected approval queue.",
                details={"approval_item_id": str(existing.id), "state": existing.state},
            )

        item = ApprovalItem(
            workspace_id=workspace_id,
            queue_id=queue.id,
            variation_id=variation.id,
            submitted_by_user_id=user.id,
            state=ApprovalState.PENDING_REVIEW.value,
            submission_count=1,
            submitted_at=utc_now(),
        )
        db.add(item)
        db.flush()

        if payload.note and payload.note.strip():
            db.add(
                ReviewComment(
                    workspace_id=workspace_id,
                    approval_item_id=item.id,
                    author_user_id=user.id,
                    body=payload.note.strip(),
                    comment_type=CommentType.SUBMISSION.value,
                )
            )
        _record_event(
            db,
            workspace_id=workspace_id,
            item_id=item.id,
            actor_id=user.id,
            action="submitted",
            from_state=None,
            to_state=ApprovalState.PENDING_REVIEW.value,
            reason=payload.note.strip() if payload.note and payload.note.strip() else None,
            metadata={"validation_status": variation.validation_status},
        )
        db.commit()
        return ApprovalService.get_item_detail(db, workspace_id=workspace_id, item_id=item.id)

    @staticmethod
    def list_queue_items(
        db: Session,
        *,
        workspace_id: UUID,
        queue_id: UUID,
        state: ApprovalState | None = None,
    ) -> list[ApprovalItemResponse]:
        ApprovalService.get_queue_or_404(db, workspace_id=workspace_id, queue_id=queue_id)
        stmt = (
            select(ApprovalItem)
            .options(
                joinedload(ApprovalItem.queue),
                joinedload(ApprovalItem.submitted_by),
                joinedload(ApprovalItem.decided_by),
                joinedload(ApprovalItem.override_by),
                joinedload(ApprovalItem.variation)
                .joinedload(AdVariation.brief)
                .joinedload(CreativeBrief.brand),
                joinedload(ApprovalItem.variation)
                .joinedload(AdVariation.brief)
                .joinedload(CreativeBrief.product),
            )
            .where(
                ApprovalItem.workspace_id == workspace_id,
                ApprovalItem.queue_id == queue_id,
            )
        )
        if state is not None:
            stmt = stmt.where(ApprovalItem.state == state.value)
        stmt = stmt.order_by(ApprovalItem.updated_at.desc())
        items = db.execute(stmt).unique().scalars().all()
        return [_serialize_item(db, item) for item in items]

    @staticmethod
    def get_item_detail(
        db: Session, *, workspace_id: UUID, item_id: UUID
    ) -> ApprovalItemDetailResponse:
        item = _load_item_full(db, workspace_id=workspace_id, item_id=item_id)
        base = _serialize_item(db, item)
        return ApprovalItemDetailResponse(
            **base.model_dump(),
            comments=[_serialize_comment(c) for c in item.comments],
            history=[_serialize_event(e) for e in item.history_events],
        )

    @staticmethod
    def _lock_item(db: Session, *, workspace_id: UUID, item_id: UUID) -> ApprovalItem:
        # Lock ONLY approval_items row (PostgreSQL disallows FOR UPDATE on outer joins).
        item = db.execute(
            select(ApprovalItem)
            .where(ApprovalItem.id == item_id, ApprovalItem.workspace_id == workspace_id)
            .with_for_update()
        ).scalar_one_or_none()
        if item is None:
            raise NotFoundError("Approval item not found.")
        return item

    @staticmethod
    def approve_item(
        db: Session,
        *,
        workspace_id: UUID,
        item_id: UUID,
        user: User,
        role: WorkspaceRole,
        payload: ApproveItemRequest,
    ) -> ApprovalItemDetailResponse:
        item = ApprovalService._lock_item(db, workspace_id=workspace_id, item_id=item_id)
        current_state = ApprovalState(item.state)
        _assert_transition(current_state, ApprovalState.APPROVED)

        if not payload.checklist.all_confirmed():
            missing = payload.checklist.missing_items()
            raise AppException(
                "All 6 human authenticity checklist confirmations are required before approval.",
                error_code="authenticity_checklist_incomplete",
                details={"missing": missing},
            )

        variation = db.get(AdVariation, item.variation_id)
        if variation is None:
            raise NotFoundError("Linked variation not found.")

        is_blocked = variation.validation_status in BLOCKED_VALIDATION_STATES
        override_used = False
        override_reason: str | None = None

        if is_blocked:
            if not payload.override_blocked:
                raise AppException(
                    f"This variation is marked '{variation.validation_status}' by the claim "
                    "validator and cannot be approved without an authorized override and reason.",
                    error_code="blocked_variation_requires_override",
                    details={"validation_status": variation.validation_status},
                )
            if role not in {WorkspaceRole.OWNER, WorkspaceRole.ADMIN}:
                raise ForbiddenError(
                    "Only workspace OWNER or ADMIN reviewers can override a blocked variation.",
                    error_code="override_not_authorized",
                )
            cleaned_reason = (payload.override_reason or "").strip()
            if len(cleaned_reason) < 10:
                raise AppException(
                    "Override reason must be at least 10 characters explaining why this blocked "
                    "variation is safe to approve.",
                    error_code="override_reason_required",
                )
            override_used = True
            override_reason = cleaned_reason
            item.override_used = True
            item.override_reason = override_reason
            item.override_by_user_id = user.id

            db.add(
                ReviewComment(
                    workspace_id=workspace_id,
                    approval_item_id=item.id,
                    author_user_id=user.id,
                    body=f"Override approval reason: {override_reason}",
                    comment_type=CommentType.OVERRIDE.value,
                )
            )

        now = utc_now()
        checklist_dict = payload.checklist.model_dump()
        item.state = ApprovalState.APPROVED.value
        item.authenticity_checklist = checklist_dict
        item.decided_by_user_id = user.id
        item.decided_at = now
        if payload.comment and payload.comment.strip():
            item.latest_feedback = payload.comment.strip()
            db.add(
                ReviewComment(
                    workspace_id=workspace_id,
                    approval_item_id=item.id,
                    author_user_id=user.id,
                    body=payload.comment.strip(),
                    comment_type=CommentType.COMMENT.value,
                )
            )

        _record_event(
            db,
            workspace_id=workspace_id,
            item_id=item.id,
            actor_id=user.id,
            action="approved_with_override" if override_used else "approved",
            from_state=current_state.value,
            to_state=ApprovalState.APPROVED.value,
            reason=override_reason or (payload.comment.strip() if payload.comment else None),
            metadata={
                "authenticity_checklist": checklist_dict,
                "override_used": override_used,
                "original_validation_status": variation.validation_status,
                "original_validation_issues": list(variation.validation_issues or []),
                "creative_fingerprint": compute_variation_creative_fingerprint(variation),
            },
        )
        db.add(item)
        db.commit()
        return ApprovalService.get_item_detail(db, workspace_id=workspace_id, item_id=item.id)

    @staticmethod
    def request_changes(
        db: Session,
        *,
        workspace_id: UUID,
        item_id: UUID,
        user: User,
        payload: RequestChangesPayload,
    ) -> ApprovalItemDetailResponse:
        item = ApprovalService._lock_item(db, workspace_id=workspace_id, item_id=item_id)
        current_state = ApprovalState(item.state)
        _assert_transition(current_state, ApprovalState.CHANGES_REQUESTED)

        item.state = ApprovalState.CHANGES_REQUESTED.value
        item.latest_feedback = payload.feedback
        item.decided_by_user_id = user.id
        item.decided_at = utc_now()

        db.add(
            ReviewComment(
                workspace_id=workspace_id,
                approval_item_id=item.id,
                author_user_id=user.id,
                body=payload.feedback,
                timestamp_seconds=payload.timestamp_seconds,
                comment_type=CommentType.CHANGE_REQUEST.value,
            )
        )
        _record_event(
            db,
            workspace_id=workspace_id,
            item_id=item.id,
            actor_id=user.id,
            action="changes_requested",
            from_state=current_state.value,
            to_state=ApprovalState.CHANGES_REQUESTED.value,
            reason=payload.feedback,
            metadata={"timestamp_seconds": payload.timestamp_seconds},
        )
        db.add(item)
        db.commit()
        return ApprovalService.get_item_detail(db, workspace_id=workspace_id, item_id=item.id)

    @staticmethod
    def reject_item(
        db: Session,
        *,
        workspace_id: UUID,
        item_id: UUID,
        user: User,
        payload: RejectItemPayload,
    ) -> ApprovalItemDetailResponse:
        item = ApprovalService._lock_item(db, workspace_id=workspace_id, item_id=item_id)
        current_state = ApprovalState(item.state)
        _assert_transition(current_state, ApprovalState.REJECTED)

        item.state = ApprovalState.REJECTED.value
        item.latest_feedback = payload.reason
        item.decided_by_user_id = user.id
        item.decided_at = utc_now()

        db.add(
            ReviewComment(
                workspace_id=workspace_id,
                approval_item_id=item.id,
                author_user_id=user.id,
                body=payload.reason,
                comment_type=CommentType.REJECTION.value,
            )
        )
        _record_event(
            db,
            workspace_id=workspace_id,
            item_id=item.id,
            actor_id=user.id,
            action="rejected",
            from_state=current_state.value,
            to_state=ApprovalState.REJECTED.value,
            reason=payload.reason,
        )
        db.add(item)
        db.commit()
        return ApprovalService.get_item_detail(db, workspace_id=workspace_id, item_id=item.id)

    @staticmethod
    def resubmit_item(
        db: Session,
        *,
        workspace_id: UUID,
        item_id: UUID,
        user: User,
        payload: ResubmitItemPayload,
    ) -> ApprovalItemDetailResponse:
        item = ApprovalService._lock_item(db, workspace_id=workspace_id, item_id=item_id)
        current_state = ApprovalState(item.state)
        _assert_transition(current_state, ApprovalState.PENDING_REVIEW)

        item.state = ApprovalState.PENDING_REVIEW.value
        item.submission_count += 1
        item.submitted_by_user_id = user.id
        item.submitted_at = utc_now()
        # Preserve previous comments and history intact; never overwrite prior feedback.

        if payload.note and payload.note.strip():
            db.add(
                ReviewComment(
                    workspace_id=workspace_id,
                    approval_item_id=item.id,
                    author_user_id=user.id,
                    body=payload.note.strip(),
                    comment_type=CommentType.SUBMISSION.value,
                )
            )
        _record_event(
            db,
            workspace_id=workspace_id,
            item_id=item.id,
            actor_id=user.id,
            action="resubmitted",
            from_state=current_state.value,
            to_state=ApprovalState.PENDING_REVIEW.value,
            reason=payload.note.strip() if payload.note and payload.note.strip() else None,
            metadata={"submission_count": item.submission_count},
        )
        db.add(item)
        db.commit()
        return ApprovalService.get_item_detail(db, workspace_id=workspace_id, item_id=item.id)

    @staticmethod
    def add_comment(
        db: Session,
        *,
        workspace_id: UUID,
        item_id: UUID,
        user: User,
        payload: ReviewCommentCreateRequest,
    ) -> ReviewCommentResponse:
        item = db.execute(
            select(ApprovalItem).where(
                ApprovalItem.id == item_id, ApprovalItem.workspace_id == workspace_id
            )
        ).scalar_one_or_none()
        if item is None:
            raise NotFoundError("Approval item not found.")

        comment = ReviewComment(
            workspace_id=workspace_id,
            approval_item_id=item.id,
            author_user_id=user.id,
            body=payload.body,
            timestamp_seconds=payload.timestamp_seconds,
            comment_type=CommentType.COMMENT.value,
        )
        db.add(comment)
        _record_event(
            db,
            workspace_id=workspace_id,
            item_id=item.id,
            actor_id=user.id,
            action="comment_added",
            from_state=item.state,
            to_state=item.state,
            reason=payload.body,
            metadata={"timestamp_seconds": payload.timestamp_seconds},
        )
        db.commit()
        db.refresh(comment)
        return ReviewCommentResponse(
            id=comment.id,
            approval_item_id=comment.approval_item_id,
            body=comment.body,
            timestamp_seconds=comment.timestamp_seconds,
            comment_type=CommentType(comment.comment_type),
            author=_actor(user),
            created_at=comment.created_at,
        )

    @staticmethod
    def get_history(
        db: Session, *, workspace_id: UUID, item_id: UUID
    ) -> ApprovalHistoryResponse:
        item = _load_item_full(db, workspace_id=workspace_id, item_id=item_id)
        return ApprovalHistoryResponse(
            item_id=item.id,
            state=ApprovalState(item.state),
            events=[_serialize_event(e) for e in item.history_events],
            comments=[_serialize_comment(c) for c in item.comments],
        )
