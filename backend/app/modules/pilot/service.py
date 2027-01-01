"""Pilot service computing real DB-backed onboarding progress, metrics, and feedback."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.modules.ai.models import AdVariation, AIGenerationRun, CreativeBrief, GenerationRunStatus
from app.modules.approvals.models import ApprovalHistoryEvent, ApprovalItem, ApprovalState
from app.modules.assets.models import MediaAsset, MediaType, UploadStatus
from app.modules.brands.models import Brand
from app.modules.exports.models import ExportRecord
from app.modules.pilot.models import PilotFeedback
from app.modules.pilot.schemas import (
    CreateFeedbackRequest,
    FeedbackResponse,
    OnboardingProgressResponse,
    OnboardingStep,
    PilotMetricsResponse,
)
from app.modules.products.models import Product
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace


def _delta_seconds(start, end) -> int | None:
    if start is None or end is None:
        return None
    diff = int(round((end - start).total_seconds()))
    return max(0, diff)


class PilotService:
    """Computes genuine onboarding/pilot events from PostgreSQL (never fabricated)."""

    @staticmethod
    def get_onboarding_progress(db: Session, *, workspace: Workspace) -> OnboardingProgressResponse:
        wid = workspace.id
        brand_count = int(
            db.execute(select(func.count(Brand.id)).where(Brand.workspace_id == wid)).scalar_one()
            or 0
        )
        product_count = int(
            db.execute(
                select(func.count(Product.id)).where(Product.workspace_id == wid)
            ).scalar_one()
            or 0
        )
        demo_count = int(
            db.execute(
                select(func.count(MediaAsset.id)).where(
                    MediaAsset.workspace_id == wid,
                    MediaAsset.media_type == MediaType.PRODUCT_DEMO_VIDEO.value,
                    MediaAsset.upload_status == UploadStatus.UPLOADED.value,
                )
            ).scalar_one()
            or 0
        )
        brief_count = int(
            db.execute(
                select(func.count(CreativeBrief.id)).where(CreativeBrief.workspace_id == wid)
            ).scalar_one()
            or 0
        )
        variation_count = int(
            db.execute(
                select(func.count(AdVariation.id)).where(AdVariation.workspace_id == wid)
            ).scalar_one()
            or 0
        )
        approved_count = int(
            db.execute(
                select(func.count(ApprovalItem.id)).where(
                    ApprovalItem.workspace_id == wid,
                    ApprovalItem.state == ApprovalState.APPROVED.value,
                )
            ).scalar_one()
            or 0
        )
        export_count = int(
            db.execute(
                select(func.count(ExportRecord.id)).where(ExportRecord.workspace_id == wid)
            ).scalar_one()
            or 0
        )
        downloaded_count = int(
            db.execute(
                select(func.count(ExportRecord.id)).where(
                    ExportRecord.workspace_id == wid,
                    ExportRecord.first_downloaded_at.is_not(None),
                )
            ).scalar_one()
            or 0
        )

        steps = [
            OnboardingStep(
                step_number=1,
                key="workspace",
                title="Create workspace",
                why="Isolates your brand assets, team roles, and billing quota.",
                href="/settings",
                completed=True,
                count=1,
            ),
            OnboardingStep(
                step_number=2,
                key="brand",
                title="Create brand profile",
                why="Sets brand colors, tone of voice, and prohibited claims.",
                href="/brands/new",
                completed=brand_count >= 1,
                count=brand_count,
            ),
            OnboardingStep(
                step_number=3,
                key="product",
                title="Add product & verified facts",
                why="Grounds AI hooks and captions in real, approved product claims.",
                href="/products",
                completed=product_count >= 1,
                count=product_count,
            ),
            OnboardingStep(
                step_number=4,
                key="demo_upload",
                title="Upload original product demo",
                why="Preserved verbatim as the authentic footage inside every exported ad.",
                href="/library",
                completed=demo_count >= 1,
                count=demo_count,
            ),
            OnboardingStep(
                step_number=5,
                key="creative_brief",
                title="Create first creative brief",
                why="Defines audience, objective, and angle for your opening test.",
                href="/projects",
                completed=brief_count >= 1,
                count=brief_count,
            ),
            OnboardingStep(
                step_number=6,
                key="variations",
                title="Generate three variations",
                why="Produces 3 distinct hooks, captions, and CTAs with claim validation.",
                href="/projects",
                completed=variation_count >= 3,
                count=variation_count,
            ),
            OnboardingStep(
                step_number=7,
                key="approval",
                title="Review & approve a variation",
                why="Enforces the human authenticity checklist before any MP4 renders.",
                href="/approvals",
                completed=approved_count >= 1,
                count=approved_count,
            ),
            OnboardingStep(
                step_number=8,
                key="render",
                title="Render your first MP4",
                why="Layers approved hook, captions, and CTA over your original demo.",
                href="/approvals",
                completed=export_count >= 1,
                count=export_count,
            ),
            OnboardingStep(
                step_number=9,
                key="download",
                title="Download finished video",
                why="Verifies end-to-end delivery from presigned object storage.",
                href="/library",
                completed=downloaded_count >= 1,
                count=downloaded_count,
            ),
        ]

        done_count = sum(1 for s in steps if s.completed)
        next_step = next((s.key for s in steps if not s.completed), None)
        return OnboardingProgressResponse(
            workspace_id=wid,
            completed_steps=done_count,
            total_steps=len(steps),
            progress_percent=int(round((done_count / len(steps)) * 100)),
            next_step_key=next_step,
            steps=steps,
        )

    @staticmethod
    def get_pilot_metrics(db: Session, *, workspace: Workspace) -> PilotMetricsResponse:
        wid = workspace.id
        brand_count = int(
            db.execute(select(func.count(Brand.id)).where(Brand.workspace_id == wid)).scalar_one()
            or 0
        )
        product_count = int(
            db.execute(
                select(func.count(Product.id)).where(Product.workspace_id == wid)
            ).scalar_one()
            or 0
        )
        demo_count = int(
            db.execute(
                select(func.count(MediaAsset.id)).where(
                    MediaAsset.workspace_id == wid,
                    MediaAsset.media_type == MediaType.PRODUCT_DEMO_VIDEO.value,
                    MediaAsset.upload_status == UploadStatus.UPLOADED.value,
                )
            ).scalar_one()
            or 0
        )
        brief_count = int(
            db.execute(
                select(func.count(CreativeBrief.id)).where(CreativeBrief.workspace_id == wid)
            ).scalar_one()
            or 0
        )

        first_gen = db.execute(
            select(func.min(AIGenerationRun.created_at)).where(
                AIGenerationRun.workspace_id == wid,
                AIGenerationRun.status == GenerationRunStatus.COMPLETED.value,
            )
        ).scalar_one_or_none()
        first_approval = db.execute(
            select(func.min(ApprovalHistoryEvent.created_at)).where(
                ApprovalHistoryEvent.workspace_id == wid,
                ApprovalHistoryEvent.action.in_(["approved", "approved_with_override"]),
            )
        ).scalar_one_or_none()
        first_export = db.execute(
            select(func.min(ExportRecord.created_at)).where(ExportRecord.workspace_id == wid)
        ).scalar_one_or_none()

        # Repeat usage within first 30 days computed from actual distinct UTC activity dates
        cutoff = workspace.created_at + timedelta(days=30)
        activity_timestamps = []
        for model in (CreativeBrief, ApprovalHistoryEvent, ExportRecord, MediaAsset):
            ts_rows = db.execute(
                select(model.created_at).where(
                    model.workspace_id == wid,
                    model.created_at >= workspace.created_at,
                    model.created_at <= cutoff,
                )
            ).scalars().all()
            activity_timestamps.extend(ts_rows)
        distinct_days = {ts.date() for ts in activity_timestamps if ts is not None}

        return PilotMetricsResponse(
            workspace_id=wid,
            workspace_created_at=workspace.created_at,
            workspace_activated=(brand_count >= 1 and product_count >= 1 and demo_count >= 1),
            time_to_first_generation_seconds=_delta_seconds(workspace.created_at, first_gen),
            time_to_first_approval_seconds=_delta_seconds(workspace.created_at, first_approval),
            time_to_first_export_seconds=_delta_seconds(workspace.created_at, first_export),
            second_creative_test_initiated=brief_count >= 2,
            second_product_added=product_count >= 2,
            repeat_usage_within_30_days=len(distinct_days) >= 2,
            distinct_active_days_30d=len(distinct_days),
        )

    @staticmethod
    def submit_feedback(
        db: Session,
        *,
        workspace_id: UUID,
        user: User,
        payload: CreateFeedbackRequest,
    ) -> FeedbackResponse:
        # Validate optional references belong to caller's workspace (prevent cross-tenant IDOR)
        if payload.product_id is not None:
            found = db.execute(
                select(Product.id).where(
                    Product.id == payload.product_id, Product.workspace_id == workspace_id
                )
            ).scalar_one_or_none()
            if found is None:
                raise NotFoundError("Referenced product not found in workspace.")
        if payload.creative_brief_id is not None:
            found = db.execute(
                select(CreativeBrief.id).where(
                    CreativeBrief.id == payload.creative_brief_id,
                    CreativeBrief.workspace_id == workspace_id,
                )
            ).scalar_one_or_none()
            if found is None:
                raise NotFoundError("Referenced creative brief not found in workspace.")
        if payload.export_record_id is not None:
            found = db.execute(
                select(ExportRecord.id).where(
                    ExportRecord.id == payload.export_record_id,
                    ExportRecord.workspace_id == workspace_id,
                )
            ).scalar_one_or_none()
            if found is None:
                raise NotFoundError("Referenced export record not found in workspace.")

        rec = PilotFeedback(
            workspace_id=workspace_id,
            submitted_by_user_id=user.id,
            category=payload.category.value,
            rating=payload.rating,
            comment=payload.comment.strip(),
            product_id=payload.product_id,
            creative_brief_id=payload.creative_brief_id,
            export_record_id=payload.export_record_id,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return FeedbackResponse.model_validate(rec)

    @staticmethod
    def list_feedback(db: Session, *, workspace_id: UUID) -> list[FeedbackResponse]:
        rows = db.execute(
            select(PilotFeedback)
            .where(PilotFeedback.workspace_id == workspace_id)
            .order_by(PilotFeedback.created_at.desc())
        ).scalars().all()
        return [FeedbackResponse.model_validate(r) for r in rows]
