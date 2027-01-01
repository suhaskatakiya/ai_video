"""Assets domain service managing direct-to-S3 uploads, checksum verification, and isolation."""

from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.core.storage import ObjectStorageProvider
from app.core.validation import (
    ALLOWED_IMAGE_CONTENT_TYPES,
    ALLOWED_VIDEO_CONTENT_TYPES,
    build_secure_storage_key,
    verify_magic_bytes,
)
from app.modules.assets.models import MediaAsset, MediaType, UploadStatus, UsageRightsStatus
from app.modules.assets.schemas import (
    DownloadUrlResponse,
    MediaAssetResponse,
    UploadCompleteRequest,
    UploadInitRequest,
    UploadInitResponse,
)
from app.modules.brands.models import Brand
from app.modules.brands.service import BrandService
from app.modules.products.service import ProductService

VIDEO_MEDIA_TYPES = {MediaType.PRODUCT_DEMO_VIDEO}


def _validate_file_spec(
    *,
    filename: str,
    content_type: str,
    file_size: int,
    media_type: MediaType,
    settings: Settings,
) -> tuple[str, int]:
    """Validate MIME type, extension match, and max size limit."""
    ext = Path(filename).suffix.lower()
    if content_type in ALLOWED_VIDEO_CONTENT_TYPES:
        is_video = True
        allowed_exts = ALLOWED_VIDEO_CONTENT_TYPES[content_type]
        max_bytes = settings.max_video_upload_bytes
    elif content_type in ALLOWED_IMAGE_CONTENT_TYPES:
        is_video = False
        allowed_exts = ALLOWED_IMAGE_CONTENT_TYPES[content_type]
        max_bytes = settings.max_image_upload_bytes
    else:
        raise AppException(
            f"Unsupported media content type '{content_type}'. Allowed videos: MP4, MOV, WEBM. "
            "Allowed images: JPG, JPEG, PNG, WEBP.",
            error_code="unsupported_media_type",
        )

    if ext not in allowed_exts:
        raise AppException(
            f"File extension '{ext or '(none)'}' does not match content type '{content_type}'.",
            error_code="invalid_file_extension",
        )

    if media_type in VIDEO_MEDIA_TYPES and not is_video:
        raise AppException(
            "Product demonstration videos must use a video format (MP4, MOV, or WEBM).",
            error_code="media_type_mismatch",
        )
    if media_type == MediaType.PRODUCT_PACKSHOT_IMAGE and is_video:
        raise AppException(
            "Product packshot images must use an image format (JPG, JPEG, PNG, or WEBP).",
            error_code="media_type_mismatch",
        )
    if media_type == MediaType.BRAND_LOGO and is_video:
        raise AppException(
            "Brand logos must use an image format (JPG, JPEG, PNG, or WEBP).",
            error_code="media_type_mismatch",
        )

    if file_size > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise AppException(
            f"File exceeds the maximum allowed size of {limit_mb:.0f} MB for this media type.",
            status_code=413,
            error_code="file_too_large",
            details={"max_bytes": max_bytes, "received_bytes": file_size},
        )

    return ext, max_bytes


def _serialize_asset(
    asset: MediaAsset,
    *,
    storage: ObjectStorageProvider,
    settings: Settings,
    include_preview: bool = True,
) -> MediaAssetResponse:
    preview_url: str | None = None
    if (
        include_preview
        and asset.upload_status == UploadStatus.UPLOADED.value
        and storage.is_configured()
    ):
        try:
            preview_url = storage.create_presigned_download_url(
                object_key=asset.storage_key,
                expires_in_seconds=settings.s3_presigned_download_expires_seconds,
            )
        except Exception:
            preview_url = None

    return MediaAssetResponse(
        id=asset.id,
        workspace_id=asset.workspace_id,
        brand_id=asset.brand_id,
        brand_name=asset.brand.name if asset.brand else None,
        product_id=asset.product_id,
        product_name=asset.product.name if asset.product else None,
        original_filename=asset.original_filename,
        storage_key=asset.storage_key,
        content_type=asset.content_type,
        file_size=asset.file_size,
        sha256_checksum=asset.sha256_checksum,
        media_type=MediaType(asset.media_type),
        width=asset.width,
        height=asset.height,
        duration_seconds=asset.duration_seconds,
        upload_status=UploadStatus(asset.upload_status),
        usage_rights_status=UsageRightsStatus(asset.usage_rights_status),
        rights_confirmation=asset.rights_confirmation,
        preview_url=preview_url,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


class AssetService:
    """Coordinates direct-to-S3 uploads, checksum verification, and tenant isolation."""

    @staticmethod
    def get_asset_or_404(db: Session, *, workspace_id: UUID, asset_id: UUID) -> MediaAsset:
        asset = db.execute(
            select(MediaAsset)
            .options(joinedload(MediaAsset.brand), joinedload(MediaAsset.product))
            .where(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id)
        ).scalar_one_or_none()
        if asset is None:
            raise NotFoundError("Media asset not found.")
        return asset

    @staticmethod
    def init_upload(
        db: Session,
        *,
        workspace_id: UUID,
        payload: UploadInitRequest,
        storage: ObjectStorageProvider,
        settings: Settings,
    ) -> UploadInitResponse:
        if not payload.rights_confirmation:
            raise AppException(
                "You must explicitly confirm that you own or are authorized to use this media.",
                error_code="rights_confirmation_required",
            )

        brand = BrandService.get_brand_or_404(
            db, workspace_id=workspace_id, brand_id=payload.brand_id
        )
        product_id: UUID | None = None
        if payload.product_id is not None:
            product = ProductService.get_product_or_404(
                db, workspace_id=workspace_id, product_id=payload.product_id
            )
            if product.brand_id != brand.id:
                raise AppException(
                    "Selected product does not belong to the selected brand.",
                    error_code="brand_product_mismatch",
                )
            product_id = product.id

        ext, _ = _validate_file_spec(
            filename=payload.filename,
            content_type=payload.content_type,
            file_size=payload.file_size,
            media_type=payload.media_type,
            settings=settings,
        )

        # Build unpredictable tenant-scoped key; never use user filename as storage path.
        storage_key = build_secure_storage_key(
            workspace_id=workspace_id,
            brand_id=brand.id,
            media_type=payload.media_type.value,
            extension=ext,
        )

        # Request presigned upload URL BEFORE committing pending DB record so unconfigured
        # storage never leaves orphan pending rows behind.
        target = storage.create_presigned_upload(
            object_key=storage_key,
            content_type=payload.content_type,
            expires_in_seconds=settings.s3_presigned_upload_expires_seconds,
        )

        safe_display_name = Path(payload.filename).name[:255] or "upload"
        asset = MediaAsset(
            workspace_id=workspace_id,
            brand_id=brand.id,
            product_id=product_id,
            original_filename=safe_display_name,
            storage_key=storage_key,
            content_type=payload.content_type,
            file_size=payload.file_size,
            sha256_checksum=payload.sha256_checksum,
            media_type=payload.media_type.value,
            upload_status=UploadStatus.PENDING.value,
            usage_rights_status=UsageRightsStatus.MERCHANT_CONFIRMED.value,
            rights_confirmation=True,
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)

        return UploadInitResponse(
            asset_id=asset.id,
            storage_key=storage_key,
            upload_url=target.upload_url,
            method=target.method,
            headers=target.headers,
            expires_in_seconds=target.expires_in_seconds,
            upload_status=UploadStatus.PENDING,
        )

    @staticmethod
    def complete_upload(
        db: Session,
        *,
        workspace_id: UUID,
        asset_id: UUID,
        payload: UploadCompleteRequest,
        storage: ObjectStorageProvider,
        settings: Settings,
    ) -> MediaAssetResponse:
        asset = AssetService.get_asset_or_404(db, workspace_id=workspace_id, asset_id=asset_id)
        if asset.upload_status == UploadStatus.UPLOADED.value:
            return _serialize_asset(asset, storage=storage, settings=settings)

        obj_info = storage.head_object(object_key=asset.storage_key)
        if obj_info is None:
            raise AppException(
                "Uploaded object was not found in storage. Complete the direct upload first.",
                status_code=400,
                error_code="uploaded_object_missing",
            )

        max_bytes = (
            settings.max_video_upload_bytes
            if asset.content_type.startswith("video/")
            else settings.max_image_upload_bytes
        )
        if obj_info.content_length <= 0 or obj_info.content_length > max_bytes:
            asset.upload_status = UploadStatus.FAILED.value
            db.add(asset)
            db.commit()
            raise AppException(
                "Uploaded object size is invalid or exceeds the allowed limit.",
                status_code=413,
                error_code="uploaded_size_invalid",
            )

        # Verify magic bytes on the leading object bytes.
        header = storage.read_object_prefix(object_key=asset.storage_key, num_bytes=64)
        if not verify_magic_bytes(asset.content_type, header):
            asset.upload_status = UploadStatus.FAILED.value
            db.add(asset)
            db.commit()
            raise AppException(
                "Uploaded file contents do not match the declared media format.",
                status_code=400,
                error_code="invalid_file_signature",
            )

        # Compute actual SHA-256 checksum from storage stream.
        actual_sha = storage.compute_object_sha256(object_key=asset.storage_key)
        expected_sha = payload.sha256_checksum or asset.sha256_checksum
        if expected_sha and actual_sha != expected_sha:
            asset.upload_status = UploadStatus.FAILED.value
            db.add(asset)
            db.commit()
            raise AppException(
                "SHA-256 checksum mismatch between declared and uploaded file.",
                status_code=400,
                error_code="checksum_mismatch",
            )

        asset.file_size = obj_info.content_length
        asset.sha256_checksum = actual_sha
        if payload.width is not None:
            asset.width = payload.width
        if payload.height is not None:
            asset.height = payload.height
        if payload.duration_seconds is not None:
            asset.duration_seconds = payload.duration_seconds
        asset.upload_status = UploadStatus.UPLOADED.value

        db.add(asset)
        db.commit()
        db.refresh(asset)
        return _serialize_asset(asset, storage=storage, settings=settings)

    @staticmethod
    def list_assets(
        db: Session,
        *,
        workspace_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
        brand_id: UUID | None = None,
        product_id: UUID | None = None,
        media_type: MediaType | None = None,
        upload_status: UploadStatus | None = None,
    ) -> list[MediaAssetResponse]:
        stmt = (
            select(MediaAsset)
            .options(joinedload(MediaAsset.brand), joinedload(MediaAsset.product))
            .where(MediaAsset.workspace_id == workspace_id)
        )
        if brand_id is not None:
            stmt = stmt.where(MediaAsset.brand_id == brand_id)
        if product_id is not None:
            stmt = stmt.where(MediaAsset.product_id == product_id)
        if media_type is not None:
            stmt = stmt.where(MediaAsset.media_type == media_type.value)
        if upload_status is not None:
            stmt = stmt.where(MediaAsset.upload_status == upload_status.value)
        stmt = stmt.order_by(MediaAsset.created_at.desc())

        assets = db.execute(stmt).scalars().all()
        return [_serialize_asset(a, storage=storage, settings=settings) for a in assets]

    @staticmethod
    def get_asset(
        db: Session,
        *,
        workspace_id: UUID,
        asset_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
    ) -> MediaAssetResponse:
        asset = AssetService.get_asset_or_404(db, workspace_id=workspace_id, asset_id=asset_id)
        return _serialize_asset(asset, storage=storage, settings=settings)

    @staticmethod
    def get_download_url(
        db: Session,
        *,
        workspace_id: UUID,
        asset_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
    ) -> DownloadUrlResponse:
        asset = AssetService.get_asset_or_404(db, workspace_id=workspace_id, asset_id=asset_id)
        if asset.upload_status != UploadStatus.UPLOADED.value:
            raise AppException(
                "Asset upload is not yet completed.",
                status_code=400,
                error_code="asset_not_uploaded",
            )
        url = storage.create_presigned_download_url(
            object_key=asset.storage_key,
            expires_in_seconds=settings.s3_presigned_download_expires_seconds,
        )
        return DownloadUrlResponse(
            asset_id=asset.id,
            download_url=url,
            expires_in_seconds=settings.s3_presigned_download_expires_seconds,
        )

    @staticmethod
    def delete_asset(
        db: Session,
        *,
        workspace_id: UUID,
        asset_id: UUID,
        storage: ObjectStorageProvider,
    ) -> None:
        from app.modules.exports.models import ExportRecord
        from app.modules.video_rendering.models import RenderJob

        asset = AssetService.get_asset_or_404(db, workspace_id=workspace_id, asset_id=asset_id)

        render_refs = int(
            db.execute(
                select(func.count(RenderJob.id)).where(
                    RenderJob.workspace_id == workspace_id,
                    (RenderJob.source_media_id == asset.id)
                    | (RenderJob.output_media_id == asset.id),
                )
            ).scalar_one()
            or 0
        )
        export_refs = int(
            db.execute(
                select(func.count(ExportRecord.id)).where(
                    ExportRecord.workspace_id == workspace_id,
                    (ExportRecord.source_media_id == asset.id)
                    | (ExportRecord.output_media_id == asset.id),
                )
            ).scalar_one()
            or 0
        )
        if render_refs > 0 or export_refs > 0:
            raise ConflictError(
                "Cannot delete media referenced by render jobs or completed exports. "
                "Original demo footage and exported MP4s are preserved for audit integrity.",
                details={"render_job_count": render_refs, "export_count": export_refs},
            )

        # Safely clear any brand logo reference before deleting.
        referencing_brands = (
            db.execute(
                select(Brand).where(
                    Brand.workspace_id == workspace_id,
                    Brand.logo_asset_id == asset.id,
                )
            )
            .scalars()
            .all()
        )
        for brand in referencing_brands:
            brand.logo_asset_id = None
            db.add(brand)

        object_key = asset.storage_key
        db.delete(asset)
        db.commit()

        # Delete remote object only AFTER DB commit succeeds so failed DB deletes
        # never destroy live stored media.
        if storage.is_configured():
            storage.delete_object(object_key=object_key)
