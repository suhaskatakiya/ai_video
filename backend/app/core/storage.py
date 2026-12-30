"""S3-compatible object storage abstraction powered by boto3.

Supports AWS S3, MinIO, Cloudflare R2, and Backblaze B2 via environment-based
endpoint and credential configuration. Never proxies large video uploads through
the FastAPI server; clients upload directly via short-lived presigned PUT URLs.
"""

import hashlib
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalServiceUnavailableError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PresignedUploadTarget:
    """Short-lived signed PUT instruction returned for direct-to-S3 uploads."""

    object_key: str
    upload_url: str
    method: str
    expires_in_seconds: int
    content_type: str
    headers: dict[str, str]


@dataclass(frozen=True)
class StoredObjectInfo:
    """Metadata returned when verifying an uploaded object exists in storage."""

    object_key: str
    content_length: int
    content_type: str | None
    etag: str | None = None


class ObjectStorageProvider(ABC):
    """Abstract contract for tenant-scoped S3-compatible media storage."""

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def create_presigned_upload(
        self,
        *,
        object_key: str,
        content_type: str,
        expires_in_seconds: int = 900,
    ) -> PresignedUploadTarget: ...

    @abstractmethod
    def create_presigned_download_url(
        self,
        *,
        object_key: str,
        expires_in_seconds: int = 900,
    ) -> str: ...

    @abstractmethod
    def head_object(self, *, object_key: str) -> StoredObjectInfo | None: ...

    @abstractmethod
    def read_object_prefix(self, *, object_key: str, num_bytes: int = 64) -> bytes: ...

    @abstractmethod
    def compute_object_sha256(self, *, object_key: str) -> str: ...

    @abstractmethod
    def download_object_to_file(self, *, object_key: str, destination_path: str) -> int: ...

    @abstractmethod
    def upload_file_to_object(
        self, *, source_path: str, object_key: str, content_type: str
    ) -> int: ...

    @abstractmethod
    def delete_object(self, *, object_key: str) -> None: ...


class S3ObjectStorageAdapter(ObjectStorageProvider):
    """Real boto3 adapter supporting AWS S3 and MinIO-compatible object stores."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = None

    def is_configured(self) -> bool:
        return self._settings.is_s3_configured

    def _require_client(self):
        if not self.is_configured():
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "S3-compatible object storage credentials are not configured.",
            )
        if self._client is None:
            endpoint_url = self._settings.s3_endpoint_url.strip() or None
            addressing_style = (
                "path" if self._settings.s3_force_path_style or endpoint_url else "auto"
            )
            boto_config = BotoConfig(
                signature_version="s3v4",
                s3={"addressing_style": addressing_style},
                retries={"max_attempts": 3, "mode": "standard"},
            )
            self._client = boto3.client(
                "s3",
                endpoint_url=endpoint_url,
                region_name=self._settings.s3_region,
                aws_access_key_id=self._settings.s3_access_key_id,
                aws_secret_access_key=self._settings.s3_secret_access_key,
                config=boto_config,
            )
        return self._client

    def create_presigned_upload(
        self,
        *,
        object_key: str,
        content_type: str,
        expires_in_seconds: int = 900,
    ) -> PresignedUploadTarget:
        client = self._require_client()
        try:
            url = client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": self._settings.s3_bucket_name,
                    "Key": object_key,
                    "ContentType": content_type,
                },
                ExpiresIn=expires_in_seconds,
                HttpMethod="PUT",
            )
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed to generate presigned upload URL: %s", exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Could not generate presigned upload URL.",
            ) from exc

        return PresignedUploadTarget(
            object_key=object_key,
            upload_url=url,
            method="PUT",
            expires_in_seconds=expires_in_seconds,
            content_type=content_type,
            headers={"Content-Type": content_type},
        )

    def create_presigned_download_url(
        self,
        *,
        object_key: str,
        expires_in_seconds: int = 900,
    ) -> str:
        client = self._require_client()
        try:
            return client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self._settings.s3_bucket_name,
                    "Key": object_key,
                },
                ExpiresIn=expires_in_seconds,
                HttpMethod="GET",
            )
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed to generate presigned download URL: %s", exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Could not generate presigned download URL.",
            ) from exc

    def head_object(self, *, object_key: str) -> StoredObjectInfo | None:
        client = self._require_client()
        try:
            meta = client.head_object(Bucket=self._settings.s3_bucket_name, Key=object_key)
        except ClientError as exc:
            error_code = str(exc.response.get("Error", {}).get("Code", ""))
            if error_code in {"404", "NoSuchKey", "NotFound"}:
                return None
            logger.exception("head_object failed for key %s: %s", object_key, exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Failed to verify uploaded object in storage.",
            ) from exc
        except BotoCoreError as exc:
            logger.exception("head_object transport error for key %s: %s", object_key, exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Object storage is currently unavailable.",
            ) from exc

        return StoredObjectInfo(
            object_key=object_key,
            content_length=int(meta.get("ContentLength", 0)),
            content_type=meta.get("ContentType"),
            etag=str(meta.get("ETag", "")).strip('"') or None,
        )

    def read_object_prefix(self, *, object_key: str, num_bytes: int = 64) -> bytes:
        client = self._require_client()
        try:
            res = client.get_object(
                Bucket=self._settings.s3_bucket_name,
                Key=object_key,
                Range=f"bytes=0-{max(0, num_bytes - 1)}",
            )
            return res["Body"].read(num_bytes)
        except (BotoCoreError, ClientError) as exc:
            logger.exception("read_object_prefix failed for key %s: %s", object_key, exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Failed to inspect uploaded object header.",
            ) from exc

    def compute_object_sha256(self, *, object_key: str) -> str:
        """Stream object chunks from S3 and compute exact SHA-256 digest."""
        client = self._require_client()
        digest = hashlib.sha256()
        try:
            res = client.get_object(Bucket=self._settings.s3_bucket_name, Key=object_key)
            body = res["Body"]
            for chunk in body.iter_chunks(chunk_size=1024 * 1024):
                if chunk:
                    digest.update(chunk)
        except (BotoCoreError, ClientError) as exc:
            logger.exception("compute_object_sha256 failed for key %s: %s", object_key, exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Failed to stream object for SHA-256 verification.",
            ) from exc
        return digest.hexdigest()

    def download_object_to_file(self, *, object_key: str, destination_path: str) -> int:
        client = self._require_client()
        try:
            client.download_file(self._settings.s3_bucket_name, object_key, destination_path)
            from pathlib import Path

            return Path(destination_path).stat().st_size
        except (BotoCoreError, ClientError) as exc:
            logger.exception("download_object_to_file failed for key %s: %s", object_key, exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Failed to download source media from storage.",
            ) from exc

    def upload_file_to_object(
        self, *, source_path: str, object_key: str, content_type: str
    ) -> int:
        client = self._require_client()
        try:
            client.upload_file(
                source_path,
                self._settings.s3_bucket_name,
                object_key,
                ExtraArgs={"ContentType": content_type},
            )
            from pathlib import Path

            return Path(source_path).stat().st_size
        except (BotoCoreError, ClientError) as exc:
            logger.exception("upload_file_to_object failed for key %s: %s", object_key, exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Failed to upload rendered MP4 to storage.",
            ) from exc

    def delete_object(self, *, object_key: str) -> None:
        client = self._require_client()
        try:
            client.delete_object(Bucket=self._settings.s3_bucket_name, Key=object_key)
        except (BotoCoreError, ClientError) as exc:
            logger.exception("delete_object failed for key %s: %s", object_key, exc)
            raise ExternalServiceUnavailableError(
                "object_storage_s3",
                "Failed to delete object from storage.",
            ) from exc


def get_storage_provider(settings: Settings = Depends(get_settings)) -> ObjectStorageProvider:
    """FastAPI dependency returning the configured S3-compatible storage adapter."""
    return S3ObjectStorageAdapter(settings)
