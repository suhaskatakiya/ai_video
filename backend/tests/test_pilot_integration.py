"""Phase 9 integration tests: real 9-step onboarding, pilot metrics, and feedback isolation."""

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.modules.ai.provider import DeterministicMockCreativeProvider, get_creative_ai_provider
from app.modules.video_rendering.runner import RenderExecutionResult, VideoRenderRunner
from app.modules.video_rendering.worker import process_next_queued_job
from tests.conftest import InMemoryStorageAdapter, workspace_headers

VALID_PASSWORD = "StrongPassword!2026"
MP4_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"PILOT_DEMO" * 32


class _FastRunner(VideoRenderRunner):
    def render(
        self,
        *,
        manifest: dict[str, Any],
        source_video_path: Path,
        output_video_path: Path,
        work_dir: Path,
        on_progress: Callable[[int], None] | None = None,
    ) -> RenderExecutionResult:
        blob = MP4_BYTES + manifest["jobId"].encode()
        output_video_path.write_bytes(blob)
        return RenderExecutionResult(
            output_path=output_video_path,
            width=int(manifest["outputWidth"]),
            height=int(manifest["outputHeight"]),
            duration_seconds=5.0,
            file_size=len(blob),
            sha256_checksum=hashlib.sha256(blob).hexdigest(),
            video_codec="h264",
            audio_codec="aac",
        )


def test_real_onboarding_progression_pilot_metrics_and_feedback(
    client: TestClient, mock_storage: InMemoryStorageAdapter
) -> None:
    client.app.dependency_overrides[get_creative_ai_provider] = (
        lambda: DeterministicMockCreativeProvider()
    )
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "founder@example.com",
            "full_name": "Pilot Founder",
            "password": VALID_PASSWORD,
        },
    ).json()
    ws_id = reg["default_workspace"]["id"]
    headers = workspace_headers(client, ws_id)

    # Fresh workspace: ONLY Step 1 (workspace) is complete — zero fake steps!
    onb0 = client.get("/api/v1/pilot/onboarding", headers=headers).json()
    assert onb0["completed_steps"] == 1
    assert onb0["total_steps"] == 9
    assert onb0["next_step_key"] == "brand"

    m0 = client.get("/api/v1/pilot/metrics", headers=headers).json()
    assert m0["workspace_activated"] is False
    assert m0["time_to_first_generation_seconds"] is None
    assert m0["time_to_first_approval_seconds"] is None
    assert m0["time_to_first_export_seconds"] is None
    assert m0["second_product_added"] is False
    assert m0["second_creative_test_initiated"] is False

    # Step 2: Brand
    brand = client.post("/api/v1/brands", json={"name": "Clay & Linen"}, headers=headers).json()
    # Step 3: Products (add 2 to verify second_product_added)
    prod = client.post(
        "/api/v1/products",
        json={
            "brand_id": brand["id"],
            "sku": "CL-01",
            "name": "Stoneware Pitcher",
            "verified_facts": [{"label": "Volume", "value": "1.2 L"}],
            "approved_claims": ["Lead-free glaze"],
        },
        headers=headers,
    ).json()
    client.post(
        "/api/v1/products",
        json={"brand_id": brand["id"], "sku": "CL-02", "name": "Matching Bowl"},
        headers=headers,
    )
    # Step 4: Upload demo video
    sha = hashlib.sha256(MP4_BYTES).hexdigest()
    init = client.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand["id"],
            "product_id": prod["id"],
            "filename": "pitcher.mp4",
            "content_type": "video/mp4",
            "file_size": len(MP4_BYTES),
            "media_type": "product_demo_video",
            "sha256_checksum": sha,
            "rights_confirmation": True,
        },
        headers=headers,
    ).json()
    mock_storage.put_fake_object(init["storage_key"], MP4_BYTES, "video/mp4")
    demo = client.post(
        f"/api/v1/assets/{init['asset_id']}/complete",
        json={"sha256_checksum": sha, "width": 1080, "height": 1920, "duration_seconds": 5.0},
        headers=headers,
    ).json()

    onb4 = client.get("/api/v1/pilot/onboarding", headers=headers).json()
    assert onb4["completed_steps"] == 4
    assert onb4["next_step_key"] == "creative_brief"

    # Steps 5 & 6: Create 2 briefs & generate 3 variations on brief 1
    brief = client.post(
        "/api/v1/ai/briefs",
        json={
            "brand_id": brand["id"],
            "product_id": prod["id"],
            "title": "Pitcher Test 1",
            "campaign_objective": "Awareness",
        },
        headers=headers,
    ).json()
    client.post(
        "/api/v1/ai/briefs",
        json={
            "brand_id": brand["id"],
            "product_id": prod["id"],
            "title": "Pitcher Test 2",
            "campaign_objective": "Conversions",
        },
        headers=headers,
    )
    gen = client.post(f"/api/v1/ai/briefs/{brief['id']}/generate", headers=headers).json()
    var1 = gen["variations"][0]

    # Step 7: Approve variation
    queue = client.post("/api/v1/approvals/queues", json={"name": "Main"}, headers=headers).json()
    item = client.post(
        "/api/v1/approvals/items",
        json={"queue_id": queue["id"], "variation_id": var1["id"]},
        headers=headers,
    ).json()
    client.post(
        f"/api/v1/approvals/items/{item['id']}/approve",
        json={
            "checklist": {
                "product_matches_actual": True,
                "claims_supported_by_facts": True,
                "captions_accurate": True,
                "no_invented_claims": True,
                "brand_tone_respected": True,
                "media_rights_confirmed": True,
            }
        },
        headers=headers,
    )

    # Step 8: Render MP4 (before download, step 9 MUST remain incomplete!)
    client.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": var1["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    )
    process_next_queued_job(
        worker_id="pilot-w1",
        storage=mock_storage,
        runner=_FastRunner(),
        settings=get_settings(),
    )
    onb8 = client.get("/api/v1/pilot/onboarding", headers=headers).json()
    assert onb8["completed_steps"] == 8
    assert onb8["next_step_key"] == "download"

    # Step 9: Download export -> marks final onboarding step complete!
    export_id = client.get("/api/v1/exports", headers=headers).json()[0]["id"]
    dl = client.get(f"/api/v1/exports/{export_id}/download", headers=headers)
    assert dl.status_code == 200
    onb9 = client.get("/api/v1/pilot/onboarding", headers=headers).json()
    assert onb9["completed_steps"] == 9
    assert onb9["progress_percent"] == 100
    assert onb9["next_step_key"] is None

    # Verify real pilot metrics
    m = client.get("/api/v1/pilot/metrics", headers=headers).json()
    assert m["workspace_activated"] is True
    assert m["time_to_first_generation_seconds"] is not None
    assert m["time_to_first_approval_seconds"] is not None
    assert m["time_to_first_export_seconds"] is not None
    assert m["second_product_added"] is True
    assert m["second_creative_test_initiated"] is True

    # Feedback validation & storage
    bad_fb = client.post(
        "/api/v1/pilot/feedback",
        json={"category": "onboarding", "rating": 9},
        headers=headers,
    )
    assert bad_fb.status_code == 422

    fb = client.post(
        "/api/v1/pilot/feedback",
        json={
            "category": "caption_accuracy",
            "rating": 5,
            "comment": "Captions stayed clean over the pour shot.",
            "product_id": prod["id"],
            "creative_brief_id": brief["id"],
            "export_record_id": export_id,
        },
        headers=headers,
    )
    assert fb.status_code == 201
    assert len(client.get("/api/v1/pilot/feedback", headers=headers).json()) == 1

    # Cross-workspace isolation on feedback & IDOR reference rejection
    c2 = TestClient(client.app)
    reg2 = c2.post(
        "/api/v1/auth/register",
        json={"email": "other-pilot@example.com", "full_name": "Other", "password": VALID_PASSWORD},
    ).json()
    h2 = workspace_headers(c2, reg2["default_workspace"]["id"])
    assert len(c2.get("/api/v1/pilot/feedback", headers=h2).json()) == 0
    idor = c2.post(
        "/api/v1/pilot/feedback",
        json={"category": "onboarding", "rating": 3, "product_id": prod["id"]},
        headers=h2,
    )
    assert idor.status_code == 404
