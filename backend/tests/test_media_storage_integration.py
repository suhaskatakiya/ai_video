"""Integration tests for presigned S3 upload flow, SHA-256 verification, and asset isolation."""

import hashlib

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.conftest import InMemoryStorageAdapter, workspace_headers

VALID_PASSWORD = "StrongPassword!2026"
VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
VALID_MP4_BYTES = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 128


def _setup_brand_and_product(app, email: str, brand_name: str):
    c = TestClient(app)
    reg = c.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Merchant User", "password": VALID_PASSWORD},
    ).json()
    ws_id = reg["default_workspace"]["id"]
    headers = workspace_headers(c, ws_id)
    brand = c.post("/api/v1/brands", json={"name": brand_name}, headers=headers).json()
    product = c.post(
        "/api/v1/products",
        json={"brand_id": brand["id"], "sku": "SKU-1", "name": "Stoneware Vase"},
        headers=headers,
    ).json()
    return c, ws_id, headers, brand, product


def test_full_upload_flow_sha256_preview_and_safe_delete(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    _ = db_session
    c, _, headers, brand, product = _setup_brand_and_product(
        client.app, "upload@example.com", "Kestrel"
    )
    sha256 = hashlib.sha256(VALID_MP4_BYTES).hexdigest()

    init_res = c.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand["id"],
            "product_id": product["id"],
            "filename": "../../secret-original-demo.mp4",
            "content_type": "video/mp4",
            "file_size": len(VALID_MP4_BYTES),
            "media_type": "product_demo_video",
            "sha256_checksum": sha256,
            "rights_confirmation": True,
        },
        headers=headers,
    )
    assert init_res.status_code == 201
    init_data = init_res.json()
    assert "secret-original-demo" not in init_data["storage_key"]
    assert ".." not in init_data["storage_key"]
    assert init_data["upload_status"] == "pending"

    # Completing before object exists fails honestly
    missing = c.post(
        f"/api/v1/assets/{init_data['asset_id']}/complete",
        json={"sha256_checksum": sha256},
        headers=headers,
    )
    assert missing.status_code == 400
    assert missing.json()["error"]["code"] == "uploaded_object_missing"

    # Simulate direct-to-S3 PUT upload
    mock_storage.put_fake_object(init_data["storage_key"], VALID_MP4_BYTES, "video/mp4")

    done = c.post(
        f"/api/v1/assets/{init_data['asset_id']}/complete",
        json={"sha256_checksum": sha256, "width": 1080, "height": 1920, "duration_seconds": 12.4},
        headers=headers,
    )
    assert done.status_code == 200
    asset = done.json()
    assert asset["upload_status"] == "uploaded"
    assert asset["sha256_checksum"] == sha256
    assert asset["usage_rights_status"] == "merchant_confirmed"
    assert asset["preview_url"] and "mock-s3.local/download/" in asset["preview_url"]

    # Filtering works
    filtered = c.get(
        f"/api/v1/assets?brand_id={brand['id']}&media_type=product_demo_video",
        headers=headers,
    ).json()
    assert len(filtered) == 1

    # Brand logo upload & logo_asset_id link cleared safely on delete
    png_sha = hashlib.sha256(VALID_PNG_BYTES).hexdigest()
    logo_init = c.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand["id"],
            "filename": "logo.png",
            "content_type": "image/png",
            "file_size": len(VALID_PNG_BYTES),
            "media_type": "brand_logo",
            "sha256_checksum": png_sha,
            "rights_confirmation": True,
        },
        headers=headers,
    ).json()
    mock_storage.put_fake_object(logo_init["storage_key"], VALID_PNG_BYTES, "image/png")
    c.post(
        f"/api/v1/assets/{logo_init['asset_id']}/complete",
        json={"sha256_checksum": png_sha},
        headers=headers,
    )
    c.patch(
        f"/api/v1/brands/{brand['id']}",
        json={"logo_asset_id": logo_init["asset_id"]},
        headers=headers,
    )

    assert c.delete(f"/api/v1/assets/{logo_init['asset_id']}", headers=headers).status_code == 204
    assert logo_init["storage_key"] not in mock_storage.objects
    refreshed_brand = c.get(f"/api/v1/brands/{brand['id']}", headers=headers).json()
    assert refreshed_brand["logo_asset_id"] is None


def test_upload_validation_and_checksum_mismatch(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    _ = db_session
    c, _, headers, brand, _ = _setup_brand_and_product(client.app, "val-up@example.com", "ValBrand")

    # Missing rights confirmation
    no_rights = c.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand["id"],
            "filename": "shot.png",
            "content_type": "image/png",
            "file_size": 1024,
            "media_type": "product_packshot_image",
            "rights_confirmation": False,
        },
        headers=headers,
    )
    assert no_rights.status_code == 400
    assert no_rights.json()["error"]["code"] == "rights_confirmation_required"

    # Unsupported MIME type
    bad_mime = c.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand["id"],
            "filename": "malware.exe",
            "content_type": "application/x-msdownload",
            "file_size": 1024,
            "media_type": "supporting_asset",
            "rights_confirmation": True,
        },
        headers=headers,
    )
    assert bad_mime.status_code == 400
    assert bad_mime.json()["error"]["code"] == "unsupported_media_type"

    # Oversized image
    too_big = c.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand["id"],
            "filename": "huge.png",
            "content_type": "image/png",
            "file_size": 25 * 1024 * 1024,
            "media_type": "product_packshot_image",
            "rights_confirmation": True,
        },
        headers=headers,
    )
    assert too_big.status_code == 413
    assert too_big.json()["error"]["code"] == "file_too_large"

    # Magic bytes mismatch
    sig_init = c.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand["id"],
            "filename": "fake.png",
            "content_type": "image/png",
            "file_size": 32,
            "media_type": "product_packshot_image",
            "rights_confirmation": True,
        },
        headers=headers,
    ).json()
    mock_storage.put_fake_object(
        sig_init["storage_key"], b"NOT A REAL PNG FILE AT ALL!!", "image/png"
    )
    bad_sig = c.post(f"/api/v1/assets/{sig_init['asset_id']}/complete", json={}, headers=headers)
    assert bad_sig.status_code == 400
    assert bad_sig.json()["error"]["code"] == "invalid_file_signature"

    # SHA-256 mismatch
    sha_init = c.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand["id"],
            "filename": "real.png",
            "content_type": "image/png",
            "file_size": len(VALID_PNG_BYTES),
            "media_type": "product_packshot_image",
            "sha256_checksum": "0" * 64,
            "rights_confirmation": True,
        },
        headers=headers,
    ).json()
    mock_storage.put_fake_object(sha_init["storage_key"], VALID_PNG_BYTES, "image/png")
    bad_sha = c.post(f"/api/v1/assets/{sha_init['asset_id']}/complete", json={}, headers=headers)
    assert bad_sha.status_code == 400
    assert bad_sha.json()["error"]["code"] == "checksum_mismatch"


def test_cross_workspace_asset_access_denied(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    _ = db_session
    ca, _, ha, brand_a, _ = _setup_brand_and_product(client.app, "asset-a@example.com", "Brand A")
    cb, _, hb, _, _ = _setup_brand_and_product(client.app, "asset-b@example.com", "Brand B")

    init_a = ca.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand_a["id"],
            "filename": "a.png",
            "content_type": "image/png",
            "file_size": len(VALID_PNG_BYTES),
            "media_type": "product_packshot_image",
            "rights_confirmation": True,
        },
        headers=ha,
    ).json()
    mock_storage.put_fake_object(init_a["storage_key"], VALID_PNG_BYTES, "image/png")
    ca.post(f"/api/v1/assets/{init_a['asset_id']}/complete", json={}, headers=ha)

    assert cb.get(f"/api/v1/assets/{init_a['asset_id']}", headers=hb).status_code == 404
    assert (
        cb.get(f"/api/v1/assets/{init_a['asset_id']}/download-url", headers=hb).status_code == 404
    )
    assert cb.delete(f"/api/v1/assets/{init_a['asset_id']}", headers=hb).status_code == 404
