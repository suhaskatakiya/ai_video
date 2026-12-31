"""Phase 6 integration tests: approval gate, immutable manifests, quotas, worker, and exports."""

import hashlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import ObjectStorageProvider
from app.db.base import utc_now
from app.modules.ai.models import AdVariation
from app.modules.ai.provider import DeterministicMockCreativeProvider, get_creative_ai_provider
from app.modules.exports.models import ExportRecord, UsageLedgerEntry, UsageType
from app.modules.users.models import User
from app.modules.video_rendering.models import RenderJob, RenderJobStatus
from app.modules.video_rendering.runner import (
    RenderExecutionError,
    RenderExecutionResult,
    VideoRenderRunner,
)
from app.modules.video_rendering.schemas import ASPECT_RATIO_DIMENSIONS
from app.modules.video_rendering.service import VideoRenderingService
from app.modules.video_rendering.worker import process_next_queued_job
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspacePlan, WorkspaceRole
from tests.conftest import InMemoryStorageAdapter, workspace_headers

VALID_PASSWORD = "StrongPassword!2026"
FAKE_MP4_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"FRAME_TEST_DEMO" * 32
FULL_CHECKLIST = {
    "product_matches_actual": True,
    "claims_supported_by_facts": True,
    "captions_accurate": True,
    "no_invented_claims": True,
    "brand_tone_respected": True,
    "media_rights_confirmed": True,
}


class DeterministicTestRenderRunner(VideoRenderRunner):
    """Deterministic runner for testing worker orchestration, ledger, and storage logic."""

    def __init__(self, *, fail_error: RenderExecutionError | None = None) -> None:
        self.fail_error = fail_error
        self.calls: list[dict[str, Any]] = []

    def render(
        self,
        *,
        manifest: dict[str, Any],
        source_video_path: Path,
        output_video_path: Path,
        work_dir: Path,
        on_progress: Callable[[int], None] | None = None,
    ) -> RenderExecutionResult:
        self.calls.append(
            {
                "manifest": manifest,
                "source_exists": source_video_path.is_file(),
                "source_size": source_video_path.stat().st_size,
            }
        )
        if self.fail_error is not None:
            raise self.fail_error
        if on_progress:
            on_progress(50)
        rendered = (
            FAKE_MP4_BYTES
            + f"|{manifest['aspectRatio']}|{manifest['jobId']}".encode()
        )
        output_video_path.write_bytes(rendered)
        return RenderExecutionResult(
            output_path=output_video_path,
            width=int(manifest["outputWidth"]),
            height=int(manifest["outputHeight"]),
            duration_seconds=8.0,
            file_size=len(rendered),
            sha256_checksum=hashlib.sha256(rendered).hexdigest(),
            video_codec="h264",
            audio_codec="aac",
        )


def _upload_demo_asset(
    c: TestClient,
    mock_storage: InMemoryStorageAdapter,
    headers: dict[str, str],
    brand_id: str,
    product_id: str,
    filename: str = "demo.mp4",
) -> dict[str, Any]:
    sha = hashlib.sha256(FAKE_MP4_BYTES).hexdigest()
    init = c.post(
        "/api/v1/assets/upload-init",
        json={
            "brand_id": brand_id,
            "product_id": product_id,
            "filename": filename,
            "content_type": "video/mp4",
            "file_size": len(FAKE_MP4_BYTES),
            "media_type": "product_demo_video",
            "sha256_checksum": sha,
            "rights_confirmation": True,
        },
        headers=headers,
    )
    assert init.status_code == 201, init.text
    storage_key = init.json()["storage_key"]
    asset_id = init.json()["asset_id"]
    mock_storage.put_fake_object(storage_key, FAKE_MP4_BYTES, "video/mp4")

    done = c.post(
        f"/api/v1/assets/{asset_id}/complete",
        json={"sha256_checksum": sha, "width": 1080, "height": 1920, "duration_seconds": 8.0},
        headers=headers,
    )
    assert done.status_code == 200, done.text
    return done.json()


def _bootstrap_approved_flow(
    app,
    mock_storage: InMemoryStorageAdapter,
    email: str = "render@example.com",
    *,
    approve: bool = True,
):
    app.dependency_overrides[get_creative_ai_provider] = (
        lambda: DeterministicMockCreativeProvider()
    )
    c = TestClient(app)
    reg = c.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Render Owner", "password": VALID_PASSWORD},
    ).json()
    ws_id = reg["default_workspace"]["id"]
    headers = workspace_headers(c, ws_id)

    brand = c.post(
        "/api/v1/brands",
        json={
            "name": "Atelier Glass",
            "primary_color": "#111214",
            "secondary_color": "#D94E28",
            "prohibited_claims": ["Unbreakable"],
        },
        headers=headers,
    ).json()
    product = c.post(
        "/api/v1/products",
        json={
            "brand_id": brand["id"],
            "sku": "ATG-01",
            "name": "Borosilicate Carafe",
            "verified_facts": [{"label": "Capacity", "value": "1000 ml"}],
            "approved_claims": ["Dishwasher safe glass carafe"],
        },
        headers=headers,
    ).json()
    demo = _upload_demo_asset(c, mock_storage, headers, brand["id"], product["id"])

    brief = c.post(
        "/api/v1/ai/briefs",
        json={
            "brand_id": brand["id"],
            "product_id": product["id"],
            "title": "Spring Pour Brief",
            "campaign_objective": "Product awareness",
        },
        headers=headers,
    ).json()
    gen = c.post(f"/api/v1/ai/briefs/{brief['id']}/generate", headers=headers).json()
    variation = gen["variations"][0]

    queue = c.post(
        "/api/v1/approvals/queues",
        json={"name": "Main Review Queue"},
        headers=headers,
    ).json()
    item = c.post(
        "/api/v1/approvals/items",
        json={"queue_id": queue["id"], "variation_id": variation["id"]},
        headers=headers,
    ).json()

    if approve:
        approved = c.post(
            f"/api/v1/approvals/items/{item['id']}/approve",
            json={"checklist": FULL_CHECKLIST, "note": "Looks authentic."},
            headers=headers,
        )
        assert approved.status_code == 200, approved.text
        item = approved.json()

    return c, ws_id, headers, brand, product, demo, brief, variation, queue, item


def test_all_four_aspect_ratios_render_and_export(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    c, ws_id, headers, _, _, demo, _, variation, _, item = _bootstrap_approved_flow(
        client.app, mock_storage, "ratios@example.com"
    )
    settings = get_settings()
    runner = DeterministicTestRenderRunner()

    for ratio, (exp_w, exp_h) in ASPECT_RATIO_DIMENSIONS.items():
        create_res = c.post(
            "/api/v1/renders",
            json={
                "approval_item_id": item["id"],
                "variation_id": variation["id"],
                "source_media_id": demo["id"],
                "aspect_ratio": ratio,
            },
            headers=headers,
        )
        assert create_res.status_code == 201, create_res.text
        job = create_res.json()
        assert job["status"] == "queued"
        assert job["render_manifest"]["outputWidth"] == exp_w
        assert job["render_manifest"]["outputHeight"] == exp_h
        assert job["render_manifest"]["openingHook"]["headline"] == variation["opening_hook"]
        assert job["render_manifest"]["cta"]["label"] == variation["cta"]
        assert len(job["render_manifest"]["captions"]) > 0

        processed = process_next_queued_job(
            worker_id="worker-test-1",
            storage=mock_storage,
            runner=runner,
            settings=settings,
        )
        assert processed is not None
        assert processed.status == RenderJobStatus.COMPLETED.value
        assert processed.progress == 100
        assert processed.output_media_id is not None
        assert processed.output_checksum is not None

    exports_res = c.get("/api/v1/exports", headers=headers)
    assert exports_res.status_code == 200
    exports = exports_res.json()
    assert len(exports) == 4
    ratios_seen = {e["aspect_ratio"]: (e["width"], e["height"]) for e in exports}
    assert ratios_seen == ASPECT_RATIO_DIMENSIONS

    # Verify presigned download URL works and is scoped
    dl = c.get(f"/api/v1/exports/{exports[0]['id']}/download", headers=headers)
    assert dl.status_code == 200
    assert dl.json()["download_url"].startswith("https://mock-s3.local/download/")
    assert dl.json()["export_id"] == exports[0]["id"]
    assert dl.json()["filename"].endswith(".mp4")

    # Verify real dashboard stats
    stats = c.get("/api/v1/exports/stats", headers=headers)
    assert stats.status_code == 200
    assert stats.json()["total_exports"] == 4
    assert stats.json()["exports_this_month"] == 4
    assert stats.json()["remaining_quota"] == 8
    assert stats.json()["queued_jobs"] == 0
    assert stats.json()["processing_jobs"] == 0

    # Verify append-only ledger: 4 reservations (+1) + 4 commit markers (0) = 4 net
    entries = db_session.execute(
        select(UsageLedgerEntry).where(UsageLedgerEntry.workspace_id == UUID(ws_id))
    ).scalars().all()
    assert len(entries) == 8
    assert sum(e.quantity for e in entries) == 4


def test_approval_gate_blocks_unapproved_and_modified_variations(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    c, ws_id, headers, brand, product, demo, _, variation, queue, item = _bootstrap_approved_flow(
        client.app, mock_storage, "gate@example.com", approve=False
    )

    # Pending review -> blocked
    r_pending = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": variation["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    )
    assert r_pending.status_code == 400
    assert r_pending.json()["error"]["code"] == "approval_required"

    # Changes requested -> blocked
    c.post(
        f"/api/v1/approvals/items/{item['id']}/request-changes",
        json={"feedback": "Tighten the opening hook."},
        headers=headers,
    )
    r_changes = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": variation["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    )
    assert r_changes.status_code == 400
    assert r_changes.json()["error"]["code"] == "approval_required"

    # Rejected -> blocked
    c.post(
        f"/api/v1/approvals/items/{item['id']}/reject",
        json={"reason": "Not aligned with campaign."},
        headers=headers,
    )
    r_rejected = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": variation["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    )
    assert r_rejected.status_code == 400
    assert r_rejected.json()["error"]["code"] == "approval_required"

    # Re-create & approve on second variation, then mutate variation text -> requires reapproval
    brief_id = c.get("/api/v1/ai/briefs", headers=headers).json()[0]["id"]
    variation2 = c.get(
        f"/api/v1/ai/briefs/{brief_id}/variations",
        headers=headers,
    ).json()[1]
    item2 = c.post(
        "/api/v1/approvals/items",
        json={"queue_id": queue["id"], "variation_id": variation2["id"]},
        headers=headers,
    ).json()
    assert (
        c.post(
            f"/api/v1/approvals/items/{item2['id']}/approve",
            json={"checklist": FULL_CHECKLIST},
            headers=headers,
        ).status_code
        == 200
    )

    # Wrong product media rejected
    other_product = c.post(
        "/api/v1/products",
        json={"brand_id": brand["id"], "sku": "ATG-02", "name": "Other Glass"},
        headers=headers,
    ).json()
    other_demo = _upload_demo_asset(
        c, mock_storage, headers, brand["id"], other_product["id"], "other.mp4"
    )
    r_wrong_media = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item2["id"],
            "variation_id": variation2["id"],
            "source_media_id": other_demo["id"],
        },
        headers=headers,
    )
    assert r_wrong_media.status_code == 400
    assert r_wrong_media.json()["error"]["code"] == "source_media_product_mismatch"

    # Simulate tampering with approved variation copy directly in DB
    var_row = db_session.get(AdVariation, UUID(variation2["id"]))
    assert var_row is not None
    var_row.opening_hook = "Tampered unapproved headline!"
    db_session.add(var_row)
    db_session.commit()

    r_tampered = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item2["id"],
            "variation_id": variation2["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    )
    assert r_tampered.status_code == 409
    assert r_tampered.json()["error"]["code"] == "reapproval_required"

    # Cross-workspace approval reference rejected (404)
    c2 = TestClient(client.app)
    reg2 = c2.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@example.com",
            "full_name": "Other Tenant",
            "password": VALID_PASSWORD,
        },
    ).json()
    ws2_headers = workspace_headers(c2, reg2["default_workspace"]["id"])
    r_cross = c2.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item2["id"],
            "variation_id": variation2["id"],
            "source_media_id": demo["id"],
        },
        headers=ws2_headers,
    )
    assert r_cross.status_code == 404


def test_starter_12_export_limit_agency_unlimited_and_concurrency(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    c, ws_id, headers, _, _, demo, _, variation, _, item = _bootstrap_approved_flow(
        client.app, mock_storage, "quota@example.com"
    )

    # Fire 15 concurrent render requests against Starter limit of 12
    def _submit(i: int):
        return c.post(
            "/api/v1/renders",
            json={
                "approval_item_id": item["id"],
                "variation_id": variation["id"],
                "source_media_id": demo["id"],
                "aspect_ratio": "9:16",
                "idempotency_key": f"concurrent-key-{i:02d}",
            },
            headers=headers,
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_submit, range(15)))

    statuses = [r.status_code for r in results]
    assert statuses.count(201) == 12
    assert statuses.count(402) == 3

    # Duplicate idempotency key does NOT consume a 13th slot
    dup = _submit(0)
    assert dup.status_code == 201
    quota = c.get("/api/v1/renders/quota", headers=headers).json()
    assert quota["used"] == 12
    assert quota["limit"] == 12
    assert quota["remaining"] == 0

    # Upgrade to Agency -> unlimited exports (limit=None)
    ws = db_session.get(Workspace, UUID(ws_id))
    assert ws is not None
    ws.plan = WorkspacePlan.AGENCY.value
    db_session.add(ws)
    db_session.commit()

    agency_res = _submit(99)
    assert agency_res.status_code == 201
    agency_quota = c.get("/api/v1/renders/quota", headers=headers).json()
    assert agency_quota["limit"] is None
    assert agency_quota["remaining"] is None
    assert agency_quota["used"] == 13


def test_failed_render_releases_quota_retry_no_double_charge_and_cancel(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    c, ws_id, headers, _, _, demo, _, variation, _, item = _bootstrap_approved_flow(
        client.app, mock_storage, "retry@example.com"
    )
    settings = get_settings()

    # Create 1 job -> used=1
    job = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": variation["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    ).json()
    assert c.get("/api/v1/renders/quota", headers=headers).json()["used"] == 1

    # Fail during render -> quota released (used=0)
    fail_runner = DeterministicTestRenderRunner(
        fail_error=RenderExecutionError("remotion_crash", "Simulated crash", retryable=True)
    )
    failed = process_next_queued_job(
        worker_id="w1", storage=mock_storage, runner=fail_runner, settings=settings
    )
    assert failed is not None and failed.status == RenderJobStatus.FAILED.value
    assert c.get("/api/v1/renders/quota", headers=headers).json()["used"] == 0

    # Retry -> re-reserves exactly 1 unit (used=1, not 2!)
    retried = c.post(f"/api/v1/renders/{job['id']}/retry", headers=headers)
    assert retried.status_code == 200
    assert retried.json()["status"] == "queued"
    assert c.get("/api/v1/renders/quota", headers=headers).json()["used"] == 1

    # Successful retry commits -> net used still 1
    ok_runner = DeterministicTestRenderRunner()
    done = process_next_queued_job(
        worker_id="w1", storage=mock_storage, runner=ok_runner, settings=settings
    )
    assert done is not None and done.status == RenderJobStatus.COMPLETED.value
    assert c.get("/api/v1/renders/quota", headers=headers).json()["used"] == 1

    # Cancel queued job releases reservation (net stays 1)
    j2 = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": variation["id"],
            "source_media_id": demo["id"],
            "aspect_ratio": "1:1",
        },
        headers=headers,
    ).json()
    assert c.get("/api/v1/renders/quota", headers=headers).json()["used"] == 2
    cancelled = c.post(f"/api/v1/renders/{j2['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert c.get("/api/v1/renders/quota", headers=headers).json()["used"] == 1

    # Verify ledger immutability (contains reserve, release, reserve, commit, reserve, release)
    entries = db_session.execute(
        select(UsageLedgerEntry)
        .where(UsageLedgerEntry.workspace_id == UUID(ws_id))
        .order_by(UsageLedgerEntry.created_at.asc())
    ).scalars().all()
    usage_types = [e.usage_type for e in entries]
    assert UsageType.EXPORT_RESERVED.value in usage_types
    assert UsageType.EXPORT_RELEASED.value in usage_types
    assert UsageType.EXPORT_COMMITTED.value in usage_types


def test_worker_skip_locked_stale_recovery_and_storage_failure(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    c, _, headers, _, _, demo, _, variation, _, item = _bootstrap_approved_flow(
        client.app, mock_storage, "worker@example.com"
    )
    settings = get_settings()

    job_res = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": variation["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    )
    job_id = UUID(job_res.json()["id"])

    # Worker 1 claims job; Worker 2 gets None (duplicate protection)
    claimed1 = VideoRenderingService.claim_next_job(db_session, worker_id="w1", settings=settings)
    assert claimed1 is not None and claimed1.id == job_id
    claimed2 = VideoRenderingService.claim_next_job(db_session, worker_id="w2", settings=settings)
    assert claimed2 is None

    # Simulate crashed worker with stale lock -> Worker 2 recovers it
    claimed1.locked_at = utc_now() - timedelta(seconds=settings.render_stale_lock_seconds + 30)
    db_session.add(claimed1)
    db_session.commit()

    recovered = VideoRenderingService.claim_next_job(db_session, worker_id="w2", settings=settings)
    assert recovered is not None and recovered.id == job_id and recovered.attempts == 2

    # Simulate storage upload checksum mismatch -> job fails, object deleted, quota released
    class CorruptUploadStorage(InMemoryStorageAdapter):
        def compute_object_sha256(self, *, object_key: str) -> str:
            return "0" * 64

    corrupt_storage = CorruptUploadStorage()
    corrupt_storage.objects = dict(mock_storage.objects)

    result = VideoRenderingService.execute_claimed_job(
        db_session,
        job_id=job_id,
        worker_id="w2",
        storage=corrupt_storage,
        runner=DeterministicTestRenderRunner(),
        settings=settings,
    )
    assert result.status == RenderJobStatus.FAILED.value
    assert result.error_code == "output_checksum_mismatch"
    assert db_session.execute(
        select(ExportRecord).where(ExportRecord.render_job_id == job_id)
    ).scalar_one_or_none() is None
    assert c.get("/api/v1/renders/quota", headers=headers).json()["used"] == 0

    # Source missing/corrupt checksum in storage fails cleanly without calling runner
    mock_storage.objects[demo["storage_key"]] = (b"corrupted-bytes", "video/mp4")
    c.post(f"/api/v1/renders/{job_id}/retry", headers=headers)
    spy_runner = DeterministicTestRenderRunner()
    failed_src = process_next_queued_job(
        worker_id="w3", storage=mock_storage, runner=spy_runner, settings=settings
    )
    assert failed_src is not None
    assert failed_src.status == RenderJobStatus.FAILED.value
    assert failed_src.error_code == "source_checksum_mismatch"
    assert len(spy_runner.calls) == 0


def test_cross_workspace_isolation_and_viewer_rbac(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    c, ws_id, headers, _, _, demo, _, variation, _, item = _bootstrap_approved_flow(
        client.app, mock_storage, "tenant-a@example.com"
    )
    settings = get_settings()

    job = c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": variation["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    ).json()
    process_next_queued_job(
        worker_id="w1",
        storage=mock_storage,
        runner=DeterministicTestRenderRunner(),
        settings=settings,
    )
    export = c.get("/api/v1/exports", headers=headers).json()[0]

    # Tenant B cannot read/retry/cancel job or view/download export
    cb = TestClient(client.app)
    reg_b = cb.post(
        "/api/v1/auth/register",
        json={
            "email": "tenant-b@example.com",
            "full_name": "Tenant B",
            "password": VALID_PASSWORD,
        },
    ).json()
    hb = workspace_headers(cb, reg_b["default_workspace"]["id"])
    assert cb.get(f"/api/v1/renders/{job['id']}", headers=hb).status_code == 404
    assert cb.post(f"/api/v1/renders/{job['id']}/retry", headers=hb).status_code == 404
    assert cb.post(f"/api/v1/renders/{job['id']}/cancel", headers=hb).status_code == 404
    assert cb.get(f"/api/v1/exports/{export['id']}", headers=hb).status_code == 404
    assert cb.get(f"/api/v1/exports/{export['id']}/download", headers=hb).status_code == 404

    # VIEWER in Tenant A cannot create, retry, or cancel render jobs
    cv = TestClient(client.app)
    reg_v = cv.post(
        "/api/v1/auth/register",
        json={"email": "viewer@example.com", "full_name": "Viewer", "password": VALID_PASSWORD},
    ).json()
    viewer_user = db_session.execute(
        select(User).where(User.email == "viewer@example.com")
    ).scalar_one()
    db_session.add(
        WorkspaceMember(
            workspace_id=UUID(ws_id),
            user_id=viewer_user.id,
            role=WorkspaceRole.VIEWER.value,
        )
    )
    db_session.commit()
    hv = workspace_headers(cv, ws_id)

    assert cv.get("/api/v1/renders", headers=hv).status_code == 200
    assert cv.get("/api/v1/exports", headers=hv).status_code == 200
    assert (
        cv.post(
            "/api/v1/renders",
            json={
                "approval_item_id": item["id"],
                "variation_id": variation["id"],
                "source_media_id": demo["id"],
            },
            headers=hv,
        ).status_code
        == 403
    )
    assert cv.post(f"/api/v1/renders/{job['id']}/retry", headers=hv).status_code == 403
    assert cv.post(f"/api/v1/renders/{job['id']}/cancel", headers=hv).status_code == 403
    _ = reg_v


def test_storage_upload_failure_releases_quota_and_marks_failed(
    client: TestClient,
    mock_storage: InMemoryStorageAdapter,
    db_session: Session,
) -> None:
    c, _, headers, _, _, demo, _, variation, _, item = _bootstrap_approved_flow(
        client.app, mock_storage, "uploadfail@example.com"
    )
    settings = get_settings()

    class FailingUploadStorage(ObjectStorageProvider):
        def __init__(self, inner: InMemoryStorageAdapter) -> None:
            self._inner = inner

        def is_configured(self) -> bool:
            return True

        def create_presigned_upload(self, **kwargs):
            return self._inner.create_presigned_upload(**kwargs)

        def create_presigned_download_url(self, **kwargs):
            return self._inner.create_presigned_download_url(**kwargs)

        def head_object(self, **kwargs):
            return self._inner.head_object(**kwargs)

        def read_object_prefix(self, **kwargs):
            return self._inner.read_object_prefix(**kwargs)

        def compute_object_sha256(self, **kwargs):
            return self._inner.compute_object_sha256(**kwargs)

        def download_object_to_file(self, **kwargs):
            return self._inner.download_object_to_file(**kwargs)

        def upload_file_to_object(self, **kwargs):
            raise RuntimeError("S3 outage")

        def delete_object(self, **kwargs):
            return self._inner.delete_object(**kwargs)

    c.post(
        "/api/v1/renders",
        json={
            "approval_item_id": item["id"],
            "variation_id": variation["id"],
            "source_media_id": demo["id"],
        },
        headers=headers,
    )
    res = process_next_queued_job(
        worker_id="w-fail",
        storage=FailingUploadStorage(mock_storage),
        runner=DeterministicTestRenderRunner(),
        settings=settings,
    )
    assert res is not None and res.status == RenderJobStatus.FAILED.value
    assert c.get("/api/v1/renders/quota", headers=headers).json()["used"] == 0
    job_row = db_session.execute(select(RenderJob)).scalar_one()
    assert job_row.error_code == "unexpected_render_error"
    _ = pytest
