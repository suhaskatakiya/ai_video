"""Video rendering service: approval gate, immutable manifest, quota ledger, and worker exec."""

import logging
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.exceptions import AppException, ConflictError, NotFoundError, QuotaExceededError
from app.core.storage import ObjectStorageProvider
from app.core.validation import build_secure_storage_key
from app.db.base import utc_now
from app.modules.ai.models import AdVariation, CreativeBrief
from app.modules.approvals.models import ApprovalHistoryEvent, ApprovalItem, ApprovalState
from app.modules.assets.models import MediaAsset, MediaType, UploadStatus, UsageRightsStatus
from app.modules.brands.models import Brand
from app.modules.exports.models import ExportRecord, UsageLedgerEntry, UsageType
from app.modules.exports.service import (
    get_current_billing_month,
    get_net_exports_used,
    get_workspace_monthly_export_limit,
)
from app.modules.products.models import Product
from app.modules.users.models import User
from app.modules.video_rendering.fingerprint import compute_variation_creative_fingerprint
from app.modules.video_rendering.models import RenderJob, RenderJobStatus
from app.modules.video_rendering.runner import (
    RenderExecutionError,
    VideoRenderRunner,
    compute_file_sha256,
)
from app.modules.video_rendering.schemas import (
    ASPECT_RATIO_DIMENSIONS,
    CreateRenderJobRequest,
    RenderJobResponse,
    RenderQuotaResponse,
)
from app.modules.workspaces.models import Workspace

logger = logging.getLogger(__name__)


def _serialize_job(job: RenderJob) -> RenderJobResponse:
    return RenderJobResponse(
        id=job.id,
        workspace_id=job.workspace_id,
        brand_id=job.brand_id,
        brand_name=job.brand.name if job.brand else None,
        product_id=job.product_id,
        product_name=job.product.name if job.product else None,
        creative_brief_id=job.creative_brief_id,
        brief_title=job.creative_brief.title if job.creative_brief else None,
        variation_id=job.variation_id,
        approval_item_id=job.approval_item_id,
        source_media_id=job.source_media_id,
        output_media_id=job.output_media_id,
        requested_by_user_id=job.requested_by_user_id,
        idempotency_key=job.idempotency_key,
        status=RenderJobStatus(job.status),
        aspect_ratio=job.aspect_ratio,  # type: ignore[arg-type]
        source_checksum=job.source_checksum,
        output_checksum=job.output_checksum,
        progress=job.progress,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        billing_period_month=job.billing_period_month,
        error_code=job.error_code,
        error_message=job.error_message,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_at=job.created_at,
        updated_at=job.updated_at,
        render_manifest=job.render_manifest,
    )


def _has_active_reservation(db: Session, *, render_job_id: UUID) -> bool:
    net = (
        db.execute(
            select(func.coalesce(func.sum(UsageLedgerEntry.quantity), 0)).where(
                UsageLedgerEntry.render_job_id == render_job_id
            )
        ).scalar_one()
        or 0
    )
    return int(net) > 0


def _build_immutable_manifest(
    *,
    job_id: UUID,
    workspace_id: UUID,
    brand: Brand,
    product: Product,
    brief: CreativeBrief,
    variation: AdVariation,
    approval_item: ApprovalItem,
    source_media: MediaAsset,
    aspect_ratio: str,
    fit_mode: str,
    preserve_original_audio: bool,
    fps: int,
    creative_fingerprint: str,
) -> dict:
    width, height = ASPECT_RATIO_DIMENSIONS[aspect_ratio]
    duration_ms = max(
        1000,
        int(round((source_media.duration_seconds or 8.0) * 1000)),
    )

    captions = []
    for seg in variation.caption_sequence or []:
        start_ms = max(0, int(round(float(seg["start_seconds"]) * 1000)))
        end_ms = min(duration_ms, int(round(float(seg["end_seconds"]) * 1000)))
        if end_ms > start_ms:
            captions.append(
                {
                    "id": f"cap-{seg['order']}",
                    "startMs": start_ms,
                    "endMs": end_ms,
                    "text": str(seg["text"]),
                    "emphasize": False,
                }
            )

    hook_ms = min(3000, duration_ms)
    cta_ms = min(2500, duration_ms)
    return {
        "jobId": str(job_id),
        "workspaceId": str(workspace_id),
        "brandId": str(brand.id),
        "productId": str(product.id),
        "creativeBriefId": str(brief.id),
        "variationId": str(variation.id),
        "approvalItemId": str(approval_item.id),
        "creativeFingerprint": creative_fingerprint,
        "aspectRatio": aspect_ratio,
        "outputWidth": width,
        "outputHeight": height,
        "fps": fps,
        "sourceDemo": {
            "assetId": str(source_media.id),
            "objectKey": source_media.storage_key,
            "durationMs": duration_ms,
            "sha256Checksum": source_media.sha256_checksum or "",
            "preserveOriginalAudio": preserve_original_audio,
            "fitMode": fit_mode,
            "trimStartMs": 0,
        },
        "brandStyle": {
            "name": brand.name,
            "primaryColor": brand.primary_color or "#111214",
            "secondaryColor": brand.secondary_color or "#D94E28",
            "fontFamily": "Inter, system-ui, -apple-system, sans-serif",
        },
        "openingHook": {
            "variantId": str(variation.id),
            "durationMs": hook_ms,
            "headline": variation.opening_hook,
            "position": "top",
            "backgroundHex": brand.primary_color or "#111214",
            "textHex": "#FAF9F6",
        },
        "captions": captions,
        "cta": {
            "durationMs": cta_ms,
            "label": variation.cta,
            "position": "bottom",
            "accentHex": brand.secondary_color or "#D94E28",
            "textHex": "#FFFFFF",
        },
    }


def _verify_approval_and_references(
    db: Session,
    *,
    workspace_id: UUID,
    payload: CreateRenderJobRequest,
) -> tuple[ApprovalItem, AdVariation, CreativeBrief, Brand, Product, MediaAsset, str]:
    """Strict security gate verifying approval status, audit event, fingerprint, and media."""
    approval_item = db.execute(
        select(ApprovalItem).where(
            ApprovalItem.id == payload.approval_item_id,
            ApprovalItem.workspace_id == workspace_id,
        )
    ).scalar_one_or_none()
    if approval_item is None:
        raise NotFoundError("Approval item not found.")

    if approval_item.state != ApprovalState.APPROVED.value:
        raise AppException(
            f"Only approved variations can be rendered (current state: '{approval_item.state}').",
            status_code=400,
            error_code="approval_required",
            details={"state": approval_item.state},
        )

    if approval_item.variation_id != payload.variation_id:
        raise AppException(
            "Requested variation does not match the approved item.",
            status_code=400,
            error_code="variation_mismatch",
        )

    variation = db.execute(
        select(AdVariation).where(
            AdVariation.id == payload.variation_id,
            AdVariation.workspace_id == workspace_id,
        )
    ).scalar_one_or_none()
    if variation is None:
        raise NotFoundError("Ad variation not found.")

    # Verify approval history contains an authoritative approval event
    approval_event = (
        db.execute(
            select(ApprovalHistoryEvent)
            .where(
                ApprovalHistoryEvent.workspace_id == workspace_id,
                ApprovalHistoryEvent.approval_item_id == approval_item.id,
                ApprovalHistoryEvent.action.in_(["approved", "approved_with_override"]),
            )
            .order_by(ApprovalHistoryEvent.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    if approval_event is None:
        raise AppException(
            "Approval audit event is missing; reapproval is required before rendering.",
            status_code=400,
            error_code="missing_approval_audit",
        )

    # Detect post-approval variation tampering
    current_fingerprint = compute_variation_creative_fingerprint(variation)
    stored_fp = (approval_event.metadata_json or {}).get("creative_fingerprint")
    if stored_fp and stored_fp != current_fingerprint:
        raise AppException(
            "Approved variation has changed since approval. Submit it for reapproval first.",
            status_code=409,
            error_code="reapproval_required",
        )
    if not stored_fp and approval_item.decided_at is not None:
        if variation.updated_at > approval_item.decided_at + timedelta(seconds=2):
            raise AppException(
                "Approved variation was modified after approval. Submit it for reapproval first.",
                status_code=409,
                error_code="reapproval_required",
            )

    brief = db.execute(
        select(CreativeBrief).where(
            CreativeBrief.id == variation.brief_id,
            CreativeBrief.workspace_id == workspace_id,
        )
    ).scalar_one_or_none()
    if brief is None:
        raise NotFoundError("Creative brief not found.")

    brand = db.execute(
        select(Brand).where(Brand.id == brief.brand_id, Brand.workspace_id == workspace_id)
    ).scalar_one_or_none()
    product = db.execute(
        select(Product).where(Product.id == brief.product_id, Product.workspace_id == workspace_id)
    ).scalar_one_or_none()
    if brand is None or product is None:
        raise NotFoundError("Associated brand or product not found.")

    source_media = db.execute(
        select(MediaAsset).where(
            MediaAsset.id == payload.source_media_id,
            MediaAsset.workspace_id == workspace_id,
        )
    ).scalar_one_or_none()
    if source_media is None:
        raise NotFoundError("Source product demo video not found.")
    if source_media.brand_id != brand.id:
        raise AppException(
            "Source media does not belong to the approved variation's brand.",
            status_code=400,
            error_code="source_media_brand_mismatch",
        )
    if source_media.product_id is not None and source_media.product_id != product.id:
        raise AppException(
            "Source media is linked to a different product.",
            status_code=400,
            error_code="source_media_product_mismatch",
        )
    if source_media.upload_status != UploadStatus.UPLOADED.value:
        raise AppException(
            "Source product demo upload is not completed.",
            status_code=400,
            error_code="source_media_not_uploaded",
        )
    if source_media.media_type != MediaType.PRODUCT_DEMO_VIDEO.value:
        raise AppException(
            "Source media must be a product demonstration video.",
            status_code=400,
            error_code="invalid_source_media_type",
        )
    if not source_media.sha256_checksum:
        raise AppException(
            "Source media is missing its SHA-256 integrity checksum.",
            status_code=400,
            error_code="source_checksum_missing",
        )

    return approval_item, variation, brief, brand, product, source_media, current_fingerprint


class VideoRenderingService:
    """Manages immutable render jobs, quota reservations, retries, cancels, and execution."""

    @staticmethod
    def get_quota(db: Session, *, workspace: Workspace) -> RenderQuotaResponse:
        month = get_current_billing_month()
        used = get_net_exports_used(db, workspace_id=workspace.id, month=month)
        limit = get_workspace_monthly_export_limit(workspace.plan)
        total_completed = (
            db.execute(
                select(func.count(ExportRecord.id)).where(
                    ExportRecord.workspace_id == workspace.id
                )
            ).scalar_one()
            or 0
        )
        return RenderQuotaResponse(
            plan=workspace.plan,
            billing_period_month=month,
            used=used,
            limit=limit,
            remaining=max(0, limit - used) if limit is not None else None,
            total_completed_exports=int(total_completed),
        )

    @staticmethod
    def _load_job_or_404(db: Session, *, workspace_id: UUID, job_id: UUID) -> RenderJob:
        job = db.execute(
            select(RenderJob)
            .options(
                joinedload(RenderJob.brand),
                joinedload(RenderJob.product),
                joinedload(RenderJob.creative_brief),
            )
            .where(RenderJob.id == job_id, RenderJob.workspace_id == workspace_id)
        ).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Render job not found.")
        return job

    @staticmethod
    def create_render_job(
        db: Session,
        *,
        workspace: Workspace,
        user: User,
        payload: CreateRenderJobRequest,
        settings: Settings,
    ) -> RenderJobResponse:
        # Idempotency check returns existing job without double-charging quota
        if payload.idempotency_key:
            existing = db.execute(
                select(RenderJob).where(
                    RenderJob.workspace_id == workspace.id,
                    RenderJob.idempotency_key == payload.idempotency_key,
                )
            ).scalar_one_or_none()
            if existing is not None:
                loaded = VideoRenderingService._load_job_or_404(
                    db, workspace_id=workspace.id, job_id=existing.id
                )
                return _serialize_job(loaded)

        # Lock workspace row for concurrency-safe export quota reservation
        locked_ws = db.execute(
            select(Workspace).where(Workspace.id == workspace.id).with_for_update()
        ).scalar_one()

        (
            approval_item,
            variation,
            brief,
            brand,
            product,
            source_media,
            creative_fp,
        ) = _verify_approval_and_references(
            db, workspace_id=locked_ws.id, payload=payload
        )

        month = get_current_billing_month()
        limit = get_workspace_monthly_export_limit(locked_ws.plan)
        if limit is not None:
            used = get_net_exports_used(db, workspace_id=locked_ws.id, month=month)
            if used >= limit:
                raise QuotaExceededError(
                    f"The {locked_ws.plan} plan permits up to {limit} captioned MP4 exports "
                    f"per calendar month ({month}). Upgrade to Agency for additional exports.",
                    details={
                        "plan": locked_ws.plan,
                        "billing_period_month": month,
                        "limit": limit,
                        "used": used,
                    },
                )

        # Create job row first so manifest contains canonical jobId
        job = RenderJob(
            workspace_id=locked_ws.id,
            brand_id=brand.id,
            product_id=product.id,
            creative_brief_id=brief.id,
            variation_id=variation.id,
            approval_item_id=approval_item.id,
            source_media_id=source_media.id,
            requested_by_user_id=user.id,
            idempotency_key=payload.idempotency_key,
            status=RenderJobStatus.QUEUED.value,
            aspect_ratio=payload.aspect_ratio,
            render_manifest={},
            source_checksum=source_media.sha256_checksum or "",
            progress=0,
            billing_period_month=month,
        )
        db.add(job)
        db.flush()

        manifest = _build_immutable_manifest(
            job_id=job.id,
            workspace_id=locked_ws.id,
            brand=brand,
            product=product,
            brief=brief,
            variation=variation,
            approval_item=approval_item,
            source_media=source_media,
            aspect_ratio=payload.aspect_ratio,
            fit_mode=payload.fit_mode,
            preserve_original_audio=payload.preserve_original_audio,
            fps=settings.render_default_fps,
            creative_fingerprint=creative_fp,
        )
        job.render_manifest = manifest

        # Reserve 1 export unit atomically in append-only usage ledger
        db.add(
            UsageLedgerEntry(
                workspace_id=locked_ws.id,
                subscription_plan=locked_ws.plan,
                usage_type=UsageType.EXPORT_RESERVED.value,
                quantity=1,
                render_job_id=job.id,
                billing_period_month=month,
                note=f"Reserved export unit for {payload.aspect_ratio} render job.",
            )
        )
        db.commit()

        loaded = VideoRenderingService._load_job_or_404(
            db, workspace_id=locked_ws.id, job_id=job.id
        )
        return _serialize_job(loaded)

    @staticmethod
    def list_jobs(
        db: Session,
        *,
        workspace_id: UUID,
        status: RenderJobStatus | None = None,
    ) -> list[RenderJobResponse]:
        stmt = (
            select(RenderJob)
            .options(
                joinedload(RenderJob.brand),
                joinedload(RenderJob.product),
                joinedload(RenderJob.creative_brief),
            )
            .where(RenderJob.workspace_id == workspace_id)
        )
        if status is not None:
            stmt = stmt.where(RenderJob.status == status.value)
        stmt = stmt.order_by(RenderJob.created_at.desc())
        rows = db.execute(stmt).scalars().all()
        return [_serialize_job(j) for j in rows]

    @staticmethod
    def get_job(db: Session, *, workspace_id: UUID, job_id: UUID) -> RenderJobResponse:
        job = VideoRenderingService._load_job_or_404(db, workspace_id=workspace_id, job_id=job_id)
        return _serialize_job(job)

    @staticmethod
    def retry_job(
        db: Session,
        *,
        workspace: Workspace,
        job_id: UUID,
    ) -> RenderJobResponse:
        job = db.execute(
            select(RenderJob)
            .where(RenderJob.id == job_id, RenderJob.workspace_id == workspace.id)
            .with_for_update()
        ).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Render job not found.")

        if job.status != RenderJobStatus.FAILED.value:
            raise ConflictError(
                f"Only failed render jobs can be retried (current status: '{job.status}')."
            )

        # Re-reserve ONLY if previous failure already released the reservation.
        # Never double-charge active reservations!
        if not _has_active_reservation(db, render_job_id=job.id):
            locked_ws = db.execute(
                select(Workspace).where(Workspace.id == workspace.id).with_for_update()
            ).scalar_one()
            month = get_current_billing_month()
            limit = get_workspace_monthly_export_limit(locked_ws.plan)
            if limit is not None:
                used = get_net_exports_used(db, workspace_id=locked_ws.id, month=month)
                if used >= limit:
                    raise QuotaExceededError(
                        f"Cannot retry: monthly export quota ({limit}) is full.",
                        details={"limit": limit, "used": used},
                    )
            db.add(
                UsageLedgerEntry(
                    workspace_id=locked_ws.id,
                    subscription_plan=locked_ws.plan,
                    usage_type=UsageType.EXPORT_RESERVED.value,
                    quantity=1,
                    render_job_id=job.id,
                    billing_period_month=job.billing_period_month,
                    note="Re-reserved export unit for retry of released failed job.",
                )
            )

        job.status = RenderJobStatus.QUEUED.value
        job.progress = 0
        job.error_code = None
        job.error_message = None
        job.worker_id = None
        job.locked_at = None
        db.add(job)
        db.commit()

        loaded = VideoRenderingService._load_job_or_404(
            db, workspace_id=workspace.id, job_id=job.id
        )
        return _serialize_job(loaded)

    @staticmethod
    def cancel_job(db: Session, *, workspace: Workspace, job_id: UUID) -> RenderJobResponse:
        job = db.execute(
            select(RenderJob)
            .where(RenderJob.id == job_id, RenderJob.workspace_id == workspace.id)
            .with_for_update()
        ).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Render job not found.")

        if job.status not in {RenderJobStatus.QUEUED.value, RenderJobStatus.PROCESSING.value}:
            raise ConflictError(
                f"Cannot cancel job in '{job.status}' status."
            )

        job.status = RenderJobStatus.CANCELLED.value
        job.worker_id = None
        job.locked_at = None
        job.completed_at = utc_now()

        if _has_active_reservation(db, render_job_id=job.id):
            db.add(
                UsageLedgerEntry(
                    workspace_id=workspace.id,
                    subscription_plan=workspace.plan,
                    usage_type=UsageType.EXPORT_RELEASED.value,
                    quantity=-1,
                    render_job_id=job.id,
                    billing_period_month=job.billing_period_month,
                    note="Released reserved export unit on job cancellation.",
                )
            )

        db.add(job)
        db.commit()

        loaded = VideoRenderingService._load_job_or_404(
            db, workspace_id=workspace.id, job_id=job.id
        )
        return _serialize_job(loaded)

    @staticmethod
    def claim_next_job(
        db: Session,
        *,
        worker_id: str,
        settings: Settings,
    ) -> RenderJob | None:
        """Atomically claim one queued or stale-locked job using FOR UPDATE SKIP LOCKED."""
        now = utc_now()
        stale_cutoff = now - timedelta(seconds=settings.render_stale_lock_seconds)

        job = (
            db.execute(
                select(RenderJob)
                .where(
                    (RenderJob.status == RenderJobStatus.QUEUED.value)
                    | (
                        (RenderJob.status == RenderJobStatus.PROCESSING.value)
                        & (RenderJob.locked_at < stale_cutoff)
                    )
                )
                .order_by(RenderJob.created_at.asc())
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            .scalars()
            .first()
        )
        if job is None:
            return None

        job.status = RenderJobStatus.PROCESSING.value
        job.worker_id = worker_id
        job.locked_at = now
        job.attempts += 1
        job.started_at = job.started_at or now
        job.progress = 5
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    @staticmethod
    def execute_claimed_job(
        db: Session,
        *,
        job_id: UUID,
        worker_id: str,
        storage: ObjectStorageProvider,
        runner: VideoRenderRunner,
        settings: Settings,
    ) -> RenderJob:
        """Execute a claimed render job idempotently, upload MP4, and commit ledger."""
        job = db.get(RenderJob, job_id)
        if job is None:
            raise NotFoundError("Render job not found.")

        # Idempotent safeguard: if already completed or cancelled, do nothing.
        if job.status in {RenderJobStatus.COMPLETED.value, RenderJobStatus.CANCELLED.value}:
            return job
        if job.worker_id != worker_id:
            return job

        workspace = db.get(Workspace, job.workspace_id)
        source_media = db.get(MediaAsset, job.source_media_id)
        if workspace is None or source_media is None:
            return VideoRenderingService._fail_job(
                db,
                job=job,
                workspace=workspace,
                code="missing_source_record",
                message="Workspace or source media asset no longer exists.",
            )

        base_tmp = settings.video_engine_tmp_dir.strip() or None
        work_dir = Path(tempfile.mkdtemp(prefix=f"ft-render-{job.id.hex[:8]}-", dir=base_tmp))
        try:
            source_ext = Path(source_media.original_filename).suffix.lower() or ".mp4"
            local_source = work_dir / f"source{source_ext}"
            local_output = work_dir / "output.mp4"

            # 1. Download source demo from S3-compatible storage
            if not storage.is_configured():
                raise RenderExecutionError(
                    "storage_not_configured",
                    "Object storage is not configured on the render worker.",
                )
            storage.download_object_to_file(
                object_key=source_media.storage_key,
                destination_path=str(local_source),
            )
            if not local_source.is_file() or local_source.stat().st_size == 0:
                raise RenderExecutionError(
                    "source_download_missing",
                    "Downloaded source demo video is missing or empty.",
                )

            # 2. Verify original footage SHA-256 checksum
            actual_source_sha = compute_file_sha256(local_source)
            if actual_source_sha != job.source_checksum:
                raise RenderExecutionError(
                    "source_checksum_mismatch",
                    "Source demo SHA-256 checksum does not match recorded asset checksum.",
                )

            def _update_progress(pct: int) -> None:
                db.refresh(job)
                if job.status == RenderJobStatus.CANCELLED.value:
                    raise RenderExecutionError("cancelled", "Render job was cancelled.")
                job.progress = max(job.progress, min(95, pct))
                job.locked_at = utc_now()
                db.add(job)
                db.commit()

            # 3. Execute Remotion + FFmpeg render
            result = runner.render(
                manifest=job.render_manifest,
                source_video_path=local_source,
                output_video_path=local_output,
                work_dir=work_dir,
                on_progress=_update_progress,
            )

            # Re-check cancellation before uploading
            db.refresh(job)
            if job.status == RenderJobStatus.CANCELLED.value:
                return job

            # 4. Upload completed MP4 to tenant-scoped random object key
            output_key = build_secure_storage_key(
                workspace_id=job.workspace_id,
                brand_id=job.brand_id,
                media_type=MediaType.EXPORTED_VIDEO.value,
                extension=".mp4",
            )
            storage.upload_file_to_object(
                source_path=str(result.output_path),
                object_key=output_key,
                content_type="video/mp4",
            )

            # 5. Verify uploaded object existence, size, and SHA-256
            uploaded_info = storage.head_object(object_key=output_key)
            if uploaded_info is None or uploaded_info.content_length != result.file_size:
                raise RenderExecutionError(
                    "output_upload_verification_failed",
                    "Uploaded MP4 size verification failed in object storage.",
                    retryable=True,
                )
            uploaded_sha = storage.compute_object_sha256(object_key=output_key)
            if uploaded_sha != result.sha256_checksum:
                storage.delete_object(object_key=output_key)
                raise RenderExecutionError(
                    "output_checksum_mismatch",
                    "Uploaded MP4 SHA-256 checksum verification failed.",
                    retryable=True,
                )

            # 6. Transactionally persist output MediaAsset, ExportRecord, Ledger commit, and Job
            existing_export = db.execute(
                select(ExportRecord).where(ExportRecord.render_job_id == job.id)
            ).scalar_one_or_none()
            if existing_export is not None:
                job.status = RenderJobStatus.COMPLETED.value
                job.progress = 100
                job.completed_at = job.completed_at or utc_now()
                db.add(job)
                db.commit()
                return job

            output_asset = MediaAsset(
                workspace_id=job.workspace_id,
                brand_id=job.brand_id,
                product_id=job.product_id,
                original_filename=(
                    f"frametest-{job.id.hex[:8]}-{job.aspect_ratio.replace(':', 'x')}.mp4"
                ),
                storage_key=output_key,
                content_type="video/mp4",
                file_size=result.file_size,
                sha256_checksum=result.sha256_checksum,
                media_type=MediaType.EXPORTED_VIDEO.value,
                width=result.width,
                height=result.height,
                duration_seconds=result.duration_seconds,
                upload_status=UploadStatus.UPLOADED.value,
                usage_rights_status=UsageRightsStatus.MERCHANT_CONFIRMED.value,
                rights_confirmation=True,
            )
            db.add(output_asset)
            db.flush()

            export_record = ExportRecord(
                workspace_id=job.workspace_id,
                brand_id=job.brand_id,
                product_id=job.product_id,
                creative_brief_id=job.creative_brief_id,
                variation_id=job.variation_id,
                approval_item_id=job.approval_item_id,
                source_media_id=job.source_media_id,
                render_job_id=job.id,
                output_media_id=output_asset.id,
                export_format="mp4",
                aspect_ratio=job.aspect_ratio,
                width=result.width,
                height=result.height,
                file_size=result.file_size,
                duration_seconds=result.duration_seconds,
                sha256_checksum=result.sha256_checksum,
                billing_period_month=job.billing_period_month,
            )
            db.add(export_record)
            db.flush()

            # Append-only commit marker (net quantity remains +1 from initial reservation)
            db.add(
                UsageLedgerEntry(
                    workspace_id=job.workspace_id,
                    subscription_plan=workspace.plan,
                    usage_type=UsageType.EXPORT_COMMITTED.value,
                    quantity=0,
                    render_job_id=job.id,
                    export_record_id=export_record.id,
                    billing_period_month=job.billing_period_month,
                    note="Render completed and MP4 verified in object storage.",
                )
            )

            job.status = RenderJobStatus.COMPLETED.value
            job.progress = 100
            job.output_media_id = output_asset.id
            job.output_checksum = result.sha256_checksum
            job.completed_at = utc_now()
            job.locked_at = None
            job.error_code = None
            job.error_message = None
            db.add(job)
            db.commit()
            db.refresh(job)
            return job

        except RenderExecutionError as exc:
            if exc.code == "cancelled":
                return job
            return VideoRenderingService._fail_job(
                db,
                job=job,
                workspace=workspace,
                code=exc.code,
                message=exc.message,
            )
        except Exception as exc:
            logger.exception("Unexpected render failure for job %s: %s", job.id, exc)
            return VideoRenderingService._fail_job(
                db,
                job=job,
                workspace=workspace,
                code="unexpected_render_error",
                message="Render failed due to an unexpected worker error.",
            )
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    @staticmethod
    def _fail_job(
        db: Session,
        *,
        job: RenderJob,
        workspace: Workspace | None,
        code: str,
        message: str,
    ) -> RenderJob:
        db.rollback()
        fresh = db.get(RenderJob, job.id)
        if fresh is None:
            return job
        if fresh.status == RenderJobStatus.CANCELLED.value:
            return fresh
        fresh.status = RenderJobStatus.FAILED.value
        fresh.error_code = code[:80]
        fresh.error_message = message[:1000]
        fresh.worker_id = None
        fresh.locked_at = None
        fresh.completed_at = utc_now()
        db.add(fresh)

        # Release reserved export unit cleanly in immutable ledger
        if workspace is not None and _has_active_reservation(db, render_job_id=fresh.id):
            db.add(
                UsageLedgerEntry(
                    workspace_id=workspace.id,
                    subscription_plan=workspace.plan,
                    usage_type=UsageType.EXPORT_RELEASED.value,
                    quantity=-1,
                    render_job_id=fresh.id,
                    billing_period_month=fresh.billing_period_month,
                    note=f"Released reserved unit after failure ({code}).",
                )
            )
        db.commit()
        db.refresh(fresh)
        return fresh
