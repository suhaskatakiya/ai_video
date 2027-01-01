"""Phase 8 end-to-end QA test executing the full 17-step customer journey on PostgreSQL 17.4."""

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.modules.ai.provider import DeterministicMockCreativeProvider, get_creative_ai_provider
from app.modules.video_rendering.models import RenderJobStatus
from app.modules.video_rendering.runner import RenderExecutionResult, VideoRenderRunner
from app.modules.video_rendering.worker import process_next_queued_job
from tests.conftest import InMemoryStorageAdapter, csrf_headers, workspace_headers

VALID_PASSWORD = "StrongPassword!2026"
SAMPLE_MP4_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"E2E_DEMO_BYTES" * 40


class _DeterministicJourneyRunner(VideoRenderRunner):
    """Test-only deterministic render runner used inside backend E2E journey test."""

    def render(
        self,
        *,
        manifest: dict[str, Any],
        source_video_path: Path,
        output_video_path: Path,
        work_dir: Path,
        on_progress: Callable[[int], None] | None = None,
    ) -> RenderExecutionResult:
        if on_progress:
            on_progress(50)
        blob = SAMPLE_MP4_BYTES + f"|{manifest['aspectRatio']}|{manifest['jobId']}".encode()
        output_video_path.write_bytes(blob)
        return RenderExecutionResult(
            output_path=output_video_path,
            width=int(manifest["outputWidth"]),
            height=int(manifest["outputHeight"]),
            duration_seconds=8.0,
            file_size=len(blob),
            sha256_checksum=hashlib.sha256(blob).hexdigest(),
            video_codec="h264",
            audio_codec="aac",
        )


def test_complete_17_step_customer_journey_and_hardening_guards(
    client: TestClient, mock_storage: InMemoryStorageAdapter
) -> None:
    # Security headers & readiness endpoint sanity check
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.headers.get("X-Content-Type-Options") == "nosniff"
    assert ready.headers.get("X-Frame-Options") == "DENY"
    assert ready.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert ready.headers.get("Cache-Control") == "no-store"
    rbody = ready.json()
    assert rbody["services"]["postgresql"]["state"] == "reachable"
    assert rbody["services"]["stripe_billing"]["state"] in {"configured", "credentials_missing"}

    client.app.dependency_overrides[get_creative_ai_provider] = (
        lambda: DeterministicMockCreativeProvider()
    )

    # 1. Register a new user
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "journey@example.com",
            "full_name": "E2E Merchant",
            "password": VALID_PASSWORD,
        },
    )
    assert reg.status_code == 201, reg.text

    # 2. Create a dedicated workspace
    ws_res = client.post(
        "/api/v1/workspaces",
        json={"name": "Kestrel Homeware Studio"},
        headers=csrf_headers(client),
    )
    assert ws_res.status_code == 201, ws_res.text
    ws_id = ws_res.json()["id"]
    headers = workspace_headers(client, ws_id)

    # 3. Create a brand
    brand_res = client.post(
        "/api/v1/brands",
        json={
            "name": "Kestrel Homeware",
            "primary_color": "#111214",
            "secondary_color": "#D94E28",
            "prohibited_claims": ["Unbreakable", "FDA approved"],
            "tone_of_voice": "Calm, tactile, factual",
        },
        headers=headers,
    )
    assert brand_res.status_code == 201, brand_res.text
    brand_id = brand_res.json()["id"]

    # 4. Add a homeware product with verified facts & approved claims
    prod_res = client.post(
        "/api/v1/products",
        json={
            "brand_id": brand_id,
            "sku": "KST-CARAFE-01",
            "name": "Borosilicate Pour-Over Carafe",
            "category": "Tableware",
            "current_price": "48.00",
            "currency": "USD",
            "verified_facts": [
                {"label": "Capacity", "value": "900 ml"},
                {"label": "Material", "value": "Borosilicate glass"},
            ],
            "approved_claims": ["Dishwasher safe glass carafe", "Precision gooseneck pour"],
        },
        headers=headers,
    )
    assert prod_res.status_code == 201, prod_res.text
    product_id = prod_res.json()["id"]

    # 5. Upload an original product demonstration video (presigned init -> S3 -> SHA-256 complete)
    sha = hashlib.sha256(SAMPLE_MP4_BYTES).hexdigest()
    init = client.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand_id,
            "product_id": product_id,
            "filename": "carafe_demo.mp4",
            "content_type": "video/mp4",
            "file_size": len(SAMPLE_MP4_BYTES),
            "media_type": "product_demo_video",
            "sha256_checksum": sha,
            "rights_confirmation": True,
        },
        headers=headers,
    )
    assert init.status_code == 201, init.text
    mock_storage.put_fake_object(init.json()["storage_key"], SAMPLE_MP4_BYTES, "video/mp4")
    asset_done = client.post(
        f"/api/v1/assets/{init.json()['asset_id']}/complete",
        json={"sha256_checksum": sha, "width": 1080, "height": 1920, "duration_seconds": 8.0},
        headers=headers,
    )
    assert asset_done.status_code == 200, asset_done.text
    demo_asset_id = asset_done.json()["id"]

    # 6. Create a creative brief
    brief_res = client.post(
        "/api/v1/ai/briefs",
        json={
            "brand_id": brand_id,
            "product_id": product_id,
            "source_demo_asset_id": demo_asset_id,
            "title": "Spring Pour-Over Opening Test",
            "campaign_objective": "Conversions",
            "platform": "instagram_reels",
        },
        headers=headers,
    )
    assert brief_res.status_code == 201, brief_res.text
    brief_id = brief_res.json()["id"]

    # 7 & 8. Generate 3 variations & inspect claim validation findings
    gen = client.post(f"/api/v1/ai/briefs/{brief_id}/generate", headers=headers)
    assert gen.status_code == 200, gen.text
    variations = gen.json()["variations"]
    assert len(variations) == 3
    for v in variations:
        assert v["validation_status"] in {"passed", "warning", "blocked"}
    v1, v2, v3 = variations

    # 9. Submit variation 1 for approval
    queue = client.post(
        "/api/v1/approvals/queues",
        json={"name": "Primary Review Queue"},
        headers=headers,
    )
    assert queue.status_code == 201, queue.text
    item = client.post(
        "/api/v1/approvals/items",
        json={"queue_id": queue.json()["id"], "variation_id": v1["id"]},
        headers=headers,
    )
    assert item.status_code == 201, item.text
    item_id = item.json()["id"]

    # 10 & 11. Complete authenticity checklist and approve
    approved = client.post(
        f"/api/v1/approvals/items/{item_id}/approve",
        json={
            "checklist": {
                "product_matches_actual": True,
                "claims_supported_by_facts": True,
                "captions_accurate": True,
                "no_invented_claims": True,
                "brand_tone_respected": True,
                "media_rights_confirmed": True,
            },
            "note": "Verified against original carafe demo.",
        },
        headers=headers,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["state"] == "approved"

    # 12. Queue render job & execute via worker
    rjob = client.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item_id,
            "variation_id": v1["id"],
            "source_media_id": demo_asset_id,
            "aspect_ratio": "9:16",
            "idempotency_key": "e2e-journey-render-1",
        },
        headers=headers,
    )
    assert rjob.status_code == 201, rjob.text
    processed = process_next_queued_job(
        worker_id="e2e-worker",
        storage=mock_storage,
        runner=_DeterministicJourneyRunner(),
        settings=get_settings(),
    )
    assert processed is not None and processed.status == RenderJobStatus.COMPLETED.value

    # 13. Preview and download finished export
    exports = client.get("/api/v1/exports", headers=headers)
    assert exports.status_code == 200 and len(exports.json()) == 1
    export_id = exports.json()[0]["id"]
    dl = client.get(f"/api/v1/exports/{export_id}/download", headers=headers)
    assert dl.status_code == 200 and dl.json()["filename"].endswith(".mp4")

    # 14 & 15. Import Meta Ads Manager CSV & map ads explicitly to variations
    meta_csv = (
        "Reporting starts,Reporting ends,Campaign name,Ad ID,Ad name,"
        "Amount spent (USD),Impressions,Link clicks,Purchases,Purchases conversion value\n"
        "2026-12-10,2026-12-16,Carafe Launch,ad_a,Hook A,$120.00,4000,120,4,$384.00\n"
        "2026-12-10,2026-12-16,Carafe Launch,ad_b,Hook B,$120.00,4000,80,2,$192.00\n"
        "2026-12-10,2026-12-16,Carafe Launch,ad_c,Hook C,$15.00,300,6,,\n"
    )
    prev = client.post(
        "/api/v1/analytics/imports/preview",
        json={"filename": "meta_journey.csv", "csv_content": meta_csv},
        headers=headers,
    )
    assert prev.status_code == 200
    imp = client.post(
        "/api/v1/analytics/imports",
        json={
            "filename": "meta_journey.csv",
            "csv_content": meta_csv,
            "default_currency": "USD",
            "column_mapping": prev.json()["suggested_mapping"],
            "ad_identifier_map": {
                "ad_a": {"variation_id": v1["id"], "export_record_id": export_id},
                "ad_b": {"variation_id": v2["id"]},
                "ad_c": {"variation_id": v3["id"]},
            },
        },
        headers=headers,
    )
    assert imp.status_code == 201 and imp.json()["imported_rows"] == 3

    # 16. View creative performance comparisons & evidence-based insights
    cmp_res = client.get(
        f"/api/v1/analytics/creative-comparison?creative_brief_id={brief_id}",
        headers=headers,
    )
    assert cmp_res.status_code == 200
    cmp_body = cmp_res.json()
    assert len(cmp_body["variations"]) == 3
    assert any(i["kind"] == "higher_ctr" for i in cmp_body["insights"])
    assert any(i["kind"] == "insufficient_impressions" for i in cmp_body["insights"])

    # 17. Open billing settings summary reflecting real Starter usage
    billing = client.get("/api/v1/billing/summary", headers=headers)
    assert billing.status_code == 200
    usage = billing.json()["usage"]
    assert usage["brands_used"] == 1
    assert usage["briefs_used"] == 1
    assert usage["approval_queues_used"] == 1
    assert usage["exports_used"] == 1
    assert usage["exports_limit"] == 12

    # --- Phase 8 Integrity Hardening Guards ---
    # Deleting referenced media, brief, product, or brand must return clean 409 Conflict
    # (and NEVER destroy stored S3 objects or historical records!)
    assert client.delete(f"/api/v1/assets/{demo_asset_id}", headers=headers).status_code == 409
    assert init.json()["storage_key"] in mock_storage.objects  # Original footage preserved!
    assert client.delete(f"/api/v1/ai/briefs/{brief_id}", headers=headers).status_code == 409
    assert client.delete(f"/api/v1/products/{product_id}", headers=headers).status_code == 409
    assert client.delete(f"/api/v1/brands/{brand_id}", headers=headers).status_code == 409
