"""S3-compatible object storage abstraction.

Supports AWS S3, Cloudflare R2, MinIO, or Backblaze B2 via a shared interface.
No live uploads occur in Phase 1; calling concrete methods before Phase 3
raises `ExternalServiceUnavailableError`.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError


@dataclass(frozen=True)
class PresignedUploadTarget:
    """Signed upload instruction returned to the client for direct-to-S3 upload."""

    object_key: str
    upload_url: str
    expires_in_seconds: int
    content_type: str


class ObjectStorageProvider(ABC):
    """Abstract contract for tenant-scoped media storage."""

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    async def create_presigned_upload(
        self,
        *,
        object_key: str,
        content_type: str,
        expires_in_seconds: int = 900,
    ) -> PresignedUploadTarget: ...

    @abstractmethod
    async def create_presigned_download_url(
        self,
        *,
        object_key: str,
        expires_in_seconds: int = 900,
    ) -> str: ...

    @abstractmethod
    async def delete_object(self, *, object_key: str) -> None: ...


class S3ObjectStorageAdapter(ObjectStorageProvider):
    """Placeholder S3-compatible storage adapter (concrete boto3 wiring in Phase 3)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def is_configured(self) -> bool:
        return self._settings.is_s3_configured

    async def create_presigned_upload(
        self,
        *,
        object_key: str,
        content_type: str,
        expires_in_seconds: int = 900,
    ) -> PresignedUploadTarget:
        raise ExternalServiceUnavailableError(
            "object_storage_s3",
            "S3-compatible presigned uploads will be activated in Phase 3.",
        )

    async def create_presigned_download_url(
        self,
        *,
        object_key: str,
        expires_in_seconds: int = 900,
    ) -> str:
        raise ExternalServiceUnavailableError(
            "object_storage_s3",
            "S3-compatible presigned downloads will be activated in Phase 3.",
        )

    async def delete_object(self, *, object_key: str) -> None:
        raise ExternalServiceUnavailableError(
            "object_storage_s3",
            "S3-compatible object deletion will be activated in Phase 3.",
        )
