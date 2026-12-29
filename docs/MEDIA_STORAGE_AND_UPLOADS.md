# FrameTest AI — Media Storage and Secure Uploads

## 1. Architecture

FrameTest AI uses `ObjectStorageProvider` (`backend/app/core/storage.py`) implemented with **`boto3`** (`S3ObjectStorageAdapter`) to support **AWS S3**, **MinIO**, **Cloudflare R2**, and **Backblaze B2**. Large video files are **never** proxied through the FastAPI backend; browsers upload directly to storage using short-lived presigned PUT URLs.

## 2. Allowed Formats & Limits

- **Videos:** `video/mp4` (`.mp4`), `video/quicktime` (`.mov`), `video/webm` (`.webm`) — default max `250 MB` (`MAX_VIDEO_UPLOAD_BYTES`)
- **Images:** `image/jpeg` (`.jpg`, `.jpeg`), `image/png` (`.png`), `image/webp` (`.webp`) — default max `15 MB` (`MAX_IMAGE_UPLOAD_BYTES`)
- **Object Keys:** Unpredictable random tenant-scoped paths (`workspaces/{workspace_id}/brands/{brand_id}/{media_type}/{random_48_hex}{ext}`). User filenames are never used as storage paths.

## 3. Direct Upload Workflow

```mermaid
sequenceDiagram
    participant U as Browser (/library)
    participant A as FastAPI (/api/v1/assets)
    participant S3 as S3-Compatible Storage
    participant DB as PostgreSQL

    U->>U: Compute SHA-256 checksum (Web Crypto)
    U->>A: POST /upload-init (rights_confirmation=true)
    A->>A: Validate workspace, brand, product, MIME, ext, size
    A->>S3: Generate short-lived presigned PUT URL
    A->>DB: Insert media_assets row (upload_status=pending)
    A-->>U: Return asset_id + presigned upload_url + headers

    U->>S3: HTTP PUT file directly (real progress bar)
    U->>A: POST /{asset_id}/complete (sha256_checksum, metadata)
    A->>S3: HEAD object (exists + size check)
    A->>S3: Range GET first 64 bytes (magic-byte check)
    A->>S3: Stream GET object (verify exact SHA-256)
    A->>DB: Update upload_status=uploaded, sha256_checksum
    A-->>U: MediaAssetResponse + presigned preview_url
```

## 4. Usage Rights & Original Footage Preservation

- Every upload requires explicit `rights_confirmation=true`. Status is stored honestly as `merchant_confirmed` — FrameTest AI does **not** claim automated copyright verification.
- Original product demonstration files are preserved under immutable random keys and will never be overwritten by generated variations in Phase 6.

## 5. Safe Deletion

`DELETE /api/v1/assets/{asset_id}` clears any `brands.logo_asset_id` reference inside the transaction, deletes the object from S3 (when configured), and removes the metadata row.

## 6. Automated Testing

Tests inject `InMemoryStorageAdapter` via FastAPI `dependency_overrides[get_storage_provider]`, verifying upload initiation, missing-object rejection, invalid signatures, oversized files, SHA-256 mismatch, preview URLs, cross-tenant denial, and deletion without requiring real AWS credentials.
