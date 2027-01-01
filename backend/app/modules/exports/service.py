"""Exports domain service for listing, presigned downloads, and dashboard stats."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.core.storage import ObjectStorageProvider
from app.modules.billing.service import BillingService
from app.modules.exports.models import ExportRecord, UsageLedgerEntry
from app.modules.exports.schemas import (
    ExportDownloadResponse,
    ExportRecordResponse,
    ExportStatsResponse,
)
from app.modules.video_rendering.models import RenderJob, RenderJobStatus
from app.modules.workspaces.models import Workspace


def get_current_billing_month() -> str:
    return datetime.now(UTC).strftime("%Y-%m")


def get_workspace_monthly_export_limit(plan_code: str) -> int | None:
    catalog = BillingService.get_plan_catalog()
    for plan in catalog.plans:
        if plan.code == plan_code:
            return plan.monthly_captioned_exports
    return None


def get_net_exports_used(db: Session, *, workspace_id: UUID, month: str) -> int:
    total = (
        db.execute(
            select(func.coalesce(func.sum(UsageLedgerEntry.quantity), 0)).where(
                UsageLedgerEntry.workspace_id == workspace_id,
                UsageLedgerEntry.billing_period_month == month,
            )
        ).scalar_one()
        or 0
    )
    return max(0, int(total))


def _serialize_export(
    record: ExportRecord,
    *,
    storage: ObjectStorageProvider,
    settings: Settings,
) -> ExportRecordResponse:
    preview_url: str | None = None
    if record.output_media and storage.is_configured():
        try:
            preview_url = storage.create_presigned_download_url(
                object_key=record.output_media.storage_key,
                expires_in_seconds=settings.s3_presigned_download_expires_seconds,
            )
        except Exception:
            preview_url = None

    return ExportRecordResponse(
        id=record.id,
        workspace_id=record.workspace_id,
        brand_id=record.brand_id,
        brand_name=record.brand.name if record.brand else None,
        product_id=record.product_id,
        product_name=record.product.name if record.product else None,
        creative_brief_id=record.creative_brief_id,
        brief_title=record.creative_brief.title if record.creative_brief else None,
        variation_id=record.variation_id,
        variation_hook=record.variation.opening_hook if record.variation else None,
        variation_index=record.variation.variation_index if record.variation else None,
        approval_item_id=record.approval_item_id,
        source_media_id=record.source_media_id,
        render_job_id=record.render_job_id,
        output_media_id=record.output_media_id,
        export_format=record.export_format,
        aspect_ratio=record.aspect_ratio,
        width=record.width,
        height=record.height,
        file_size=record.file_size,
        duration_seconds=record.duration_seconds,
        sha256_checksum=record.sha256_checksum,
        billing_period_month=record.billing_period_month,
        preview_url=preview_url,
        created_at=record.created_at,
    )


class ExportService:
    """Reads completed MP4 exports and generates short-lived presigned downloads."""

    @staticmethod
    def _get_or_404(db: Session, *, workspace_id: UUID, export_id: UUID) -> ExportRecord:
        record = db.execute(
            select(ExportRecord)
            .options(
                joinedload(ExportRecord.brand),
                joinedload(ExportRecord.product),
                joinedload(ExportRecord.creative_brief),
                joinedload(ExportRecord.variation),
                joinedload(ExportRecord.output_media),
            )
            .where(ExportRecord.id == export_id, ExportRecord.workspace_id == workspace_id)
        ).scalar_one_or_none()
        if record is None:
            raise NotFoundError("Export not found.")
        return record

    @staticmethod
    def list_exports(
        db: Session,
        *,
        workspace_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
        brand_id: UUID | None = None,
        product_id: UUID | None = None,
        aspect_ratio: str | None = None,
    ) -> list[ExportRecordResponse]:
        stmt = (
            select(ExportRecord)
            .options(
                joinedload(ExportRecord.brand),
                joinedload(ExportRecord.product),
                joinedload(ExportRecord.creative_brief),
                joinedload(ExportRecord.variation),
                joinedload(ExportRecord.output_media),
            )
            .where(ExportRecord.workspace_id == workspace_id)
        )
        if brand_id is not None:
            stmt = stmt.where(ExportRecord.brand_id == brand_id)
        if product_id is not None:
            stmt = stmt.where(ExportRecord.product_id == product_id)
        if aspect_ratio:
            stmt = stmt.where(ExportRecord.aspect_ratio == aspect_ratio)
        stmt = stmt.order_by(ExportRecord.created_at.desc())

        rows = db.execute(stmt).scalars().all()
        return [_serialize_export(r, storage=storage, settings=settings) for r in rows]

    @staticmethod
    def get_export(
        db: Session,
        *,
        workspace_id: UUID,
        export_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
    ) -> ExportRecordResponse:
        record = ExportService._get_or_404(db, workspace_id=workspace_id, export_id=export_id)
        return _serialize_export(record, storage=storage, settings=settings)

    @staticmethod
    def get_download_url(
        db: Session,
        *,
        workspace_id: UUID,
        export_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
    ) -> ExportDownloadResponse:
        record = ExportService._get_or_404(db, workspace_id=workspace_id, export_id=export_id)
        url = storage.create_presigned_download_url(
            object_key=record.output_media.storage_key,
            expires_in_seconds=settings.s3_presigned_download_expires_seconds,
        )
        if record.first_downloaded_at is None:
            from app.db.base import utc_now

            record.first_downloaded_at = utc_now()
            db.add(record)
            db.commit()
        safe_ratio = record.aspect_ratio.replace(":", "x")
        filename = f"frametest-{record.id.hex[:8]}-{safe_ratio}.mp4"
        return ExportDownloadResponse(
            export_id=record.id,
            download_url=url,
            expires_in_seconds=settings.s3_presigned_download_expires_seconds,
            filename=filename,
        )

    @staticmethod
    def get_stats(db: Session, *, workspace: Workspace) -> ExportStatsResponse:
        month = get_current_billing_month()
        total_exports = (
            db.execute(
                select(func.count(ExportRecord.id)).where(
                    ExportRecord.workspace_id == workspace.id
                )
            ).scalar_one()
            or 0
        )
        used = get_net_exports_used(db, workspace_id=workspace.id, month=month)
        limit = get_workspace_monthly_export_limit(workspace.plan)
        remaining = max(0, limit - used) if limit is not None else None

        status_rows = db.execute(
            select(RenderJob.status, func.count(RenderJob.id))
            .where(RenderJob.workspace_id == workspace.id)
            .group_by(RenderJob.status)
        ).all()
        counts = {state: int(cnt) for state, cnt in status_rows}

        return ExportStatsResponse(
            total_exports=int(total_exports),
            exports_this_month=used,
            monthly_limit=limit,
            remaining_quota=remaining,
            queued_jobs=counts.get(RenderJobStatus.QUEUED.value, 0),
            processing_jobs=counts.get(RenderJobStatus.PROCESSING.value, 0),
            failed_jobs=counts.get(RenderJobStatus.FAILED.value, 0),
            billing_period_month=month,
        )
