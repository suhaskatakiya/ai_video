"""Phase 5 integration tests: approval queues, limits, concurrency, checklist, and overrides."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.ai.provider import DeterministicMockCreativeProvider, get_creative_ai_provider
from app.modules.ai.schemas import (
    CaptionSegment,
    GeneratedCreativePayload,
    GeneratedVariationItem,
)
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspacePlan, WorkspaceRole
from tests.conftest import workspace_headers

VALID_PASSWORD = "StrongPassword!2026"
FULL_CHECKLIST = {
    "product_matches_actual": True,
    "claims_supported_by_facts": True,
    "captions_accurate": True,
    "no_invented_claims": True,
    "brand_tone_respected": True,
    "media_rights_confirmed": True,
}


def _bootstrap_with_variations(app, email: str, *, adversarial: bool = False):
    if adversarial:
        bad_payload = GeneratedCreativePayload(
            insufficient_evidence=False,
            variations=[
                GeneratedVariationItem(
                    opening_hook=f"FDA approved kettle #{i} — 100% unbreakable!",
                    caption_sequence=[
                        CaptionSegment(
                            order=1,
                            start_seconds=0.0,
                            end_seconds=3.0,
                            text="Guaranteed lifetime warranty.",
                        )
                    ],
                    cta="Buy now",
                    creative_angle=f"Blocked angle {i}",
                    rationale="Triggers claim validator blocking.",
                    claims_used=["Invented claim"],
                )
                for i in range(1, 4)
            ],
        )
        app.dependency_overrides[get_creative_ai_provider] = (
            lambda: DeterministicMockCreativeProvider(override_payload=bad_payload)
        )
    else:
        app.dependency_overrides[get_creative_ai_provider] = (
            lambda: DeterministicMockCreativeProvider()
        )

    c = TestClient(app)
    reg = c.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Owner Reviewer", "password": VALID_PASSWORD},
    ).json()
    ws_id = reg["default_workspace"]["id"]
    headers = workspace_headers(c, ws_id)

    brand = c.post(
        "/api/v1/brands",
        json={"name": "Kestrel Homeware", "prohibited_claims": ["Unbreakable"]},
        headers=headers,
    ).json()
    product = c.post(
        "/api/v1/products",
        json={
            "brand_id": brand["id"],
            "sku": "KST-01",
            "name": "Ceramic Kettle",
            "verified_facts": [{"label": "Capacity", "value": "900 ml"}],
            "approved_claims": ["Precision gooseneck spout"],
        },
        headers=headers,
    ).json()
    brief = c.post(
        "/api/v1/ai/briefs",
        json={
            "brand_id": brand["id"],
            "product_id": product["id"],
            "title": "Approval Flow Brief",
            "campaign_objective": "Awareness",
        },
        headers=headers,
    ).json()
    gen = c.post(f"/api/v1/ai/briefs/{brief['id']}/generate", headers=headers).json()
    return c, ws_id, headers, brand, gen["variations"]


def test_queue_crud_starter_limit_and_agency_five_limit(
    client: TestClient, db_session: Session
) -> None:
    c, ws_id, headers, _, _ = _bootstrap_with_variations(client.app, "qcrud@example.com")

    # Starter allows 1 queue
    q1 = c.post("/api/v1/approvals/queues", json={"name": "Main Queue"}, headers=headers)
    assert q1.status_code == 201
    q1_id = q1.json()["id"]

    blocked = c.post("/api/v1/approvals/queues", json={"name": "Second Queue"}, headers=headers)
    assert blocked.status_code == 402
    assert blocked.json()["error"]["code"] == "quota_exceeded"

    # Update & get
    upd = c.patch(
        f"/api/v1/approvals/queues/{q1_id}",
        json={"description": "Primary brand review"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["description"] == "Primary brand review"

    # Safe delete empty queue works
    assert c.delete(f"/api/v1/approvals/queues/{q1_id}", headers=headers).status_code == 204

    # Agency allows up to 5 queues
    ws = db_session.get(Workspace, UUID(ws_id))
    assert ws is not None
    ws.plan = WorkspacePlan.AGENCY.value
    db_session.commit()

    for idx in range(1, 6):
        res = c.post(
            "/api/v1/approvals/queues",
            json={"name": f"Client Queue {idx}"},
            headers=headers,
        )
        assert res.status_code == 201

    sixth = c.post("/api/v1/approvals/queues", json={"name": "Client Queue 6"}, headers=headers)
    assert sixth.status_code == 402

    listing = c.get("/api/v1/approvals/queues", headers=headers).json()
    assert listing["quota"]["used"] == 5
    assert listing["quota"]["limit"] == 5
    assert listing["quota"]["remaining"] == 0


def test_concurrent_queue_creation_respects_starter_limit(
    client: TestClient, db_session: Session
) -> None:
    _ = db_session
    c, ws_id, headers, _, _ = _bootstrap_with_variations(client.app, "qconc@example.com")
    cookies = dict(c.cookies)
    csrf = headers["X-CSRF-Token"]

    def _create_queue(idx: int) -> int:
        worker = TestClient(client.app)
        for k, v in cookies.items():
            worker.cookies.set(k, v)
        res = worker.post(
            "/api/v1/approvals/queues",
            json={"name": f"Race Queue {idx}"},
            headers={"X-CSRF-Token": csrf, "X-Workspace-ID": ws_id},
        )
        return res.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(_create_queue, range(4)))

    assert codes.count(201) == 1
    assert codes.count(402) == 3


def test_full_review_workflow_checklist_comments_history_and_transitions(
    client: TestClient, db_session: Session
) -> None:
    _ = db_session
    c, _, headers, _, variations = _bootstrap_with_variations(client.app, "workflow@example.com")
    queue = c.post("/api/v1/approvals/queues", json={"name": "Review Q"}, headers=headers).json()

    # Submit variation 1
    sub = c.post(
        "/api/v1/approvals/items",
        json={
            "queue_id": queue["id"],
            "variation_id": variations[0]["id"],
            "note": "Initial draft",
        },
        headers=headers,
    )
    assert sub.status_code == 201
    item_id = sub.json()["id"]

    # Duplicate submission blocked
    dup = c.post(
        "/api/v1/approvals/items",
        json={"queue_id": queue["id"], "variation_id": variations[0]["id"]},
        headers=headers,
    )
    assert dup.status_code == 409

    # Safe queue delete blocked while item exists
    assert c.delete(f"/api/v1/approvals/queues/{queue['id']}", headers=headers).status_code == 409

    # Approve without full checklist rejected
    incomplete = c.post(
        f"/api/v1/approvals/items/{item_id}/approve",
        json={"checklist": {**FULL_CHECKLIST, "media_rights_confirmed": False}},
        headers=headers,
    )
    assert incomplete.status_code == 400
    assert incomplete.json()["error"]["code"] == "authenticity_checklist_incomplete"

    # Request changes with mandatory feedback
    chg = c.post(
        f"/api/v1/approvals/items/{item_id}/request-changes",
        json={"feedback": "Tighten the opening line.", "timestamp_seconds": 1.5},
        headers=headers,
    )
    assert chg.status_code == 200
    assert chg.json()["state"] == "changes_requested"

    # Direct approve while in changes_requested is invalid transition
    bad_trans = c.post(
        f"/api/v1/approvals/items/{item_id}/approve",
        json={"checklist": FULL_CHECKLIST},
        headers=headers,
    )
    assert bad_trans.status_code == 409

    # Add timestamped comment
    cmt = c.post(
        f"/api/v1/approvals/items/{item_id}/comments",
        json={"body": "Verified spout shot at 4s.", "timestamp_seconds": 4.0},
        headers=headers,
    )
    assert cmt.status_code == 201

    # Resubmit — preserves previous comments & history
    resub = c.post(
        f"/api/v1/approvals/items/{item_id}/resubmit",
        json={"note": "Updated hook copy."},
        headers=headers,
    )
    assert resub.status_code == 200
    assert resub.json()["state"] == "pending_review"
    assert resub.json()["submission_count"] == 2
    assert len(resub.json()["comments"]) == 4  # sub + change_req + comment + resub

    # Approve cleanly
    approved = c.post(
        f"/api/v1/approvals/items/{item_id}/approve",
        json={"checklist": FULL_CHECKLIST, "comment": "Looks authentic and ready."},
        headers=headers,
    )
    assert approved.status_code == 200
    assert approved.json()["state"] == "approved"

    # Cannot reject after approval (terminal state)
    after = c.post(
        f"/api/v1/approvals/items/{item_id}/reject",
        json={"reason": "Too late"},
        headers=headers,
    )
    assert after.status_code == 409

    # Full history audit trail preserved
    hist = c.get(f"/api/v1/approvals/items/{item_id}/history", headers=headers).json()
    actions = [e["action"] for e in hist["events"]]
    assert actions == [
        "submitted",
        "changes_requested",
        "comment_added",
        "resubmitted",
        "approved",
    ]


def test_blocked_variation_requires_authorized_override_and_audits(
    client: TestClient, db_session: Session
) -> None:
    _ = db_session
    c, _, headers, _, variations = _bootstrap_with_variations(
        client.app, "override@example.com", adversarial=True
    )
    assert variations[0]["validation_status"] == "blocked"
    queue = c.post("/api/v1/approvals/queues", json={"name": "Safety Q"}, headers=headers).json()
    item = c.post(
        "/api/v1/approvals/items",
        json={"queue_id": queue["id"], "variation_id": variations[0]["id"]},
        headers=headers,
    ).json()

    # Standard approve blocked!
    denied = c.post(
        f"/api/v1/approvals/items/{item['id']}/approve",
        json={"checklist": FULL_CHECKLIST},
        headers=headers,
    )
    assert denied.status_code == 400
    assert denied.json()["error"]["code"] == "blocked_variation_requires_override"

    # Override without sufficient reason blocked!
    short_reason = c.post(
        f"/api/v1/approvals/items/{item['id']}/approve",
        json={
            "checklist": FULL_CHECKLIST,
            "override_blocked": True,
            "override_reason": "ok",
        },
        headers=headers,
    )
    assert short_reason.status_code == 400
    assert short_reason.json()["error"]["code"] == "override_reason_required"

    # Authorized OWNER override with reason succeeds & audits completely
    overridden = c.post(
        f"/api/v1/approvals/items/{item['id']}/approve",
        json={
            "checklist": FULL_CHECKLIST,
            "override_blocked": True,
            "override_reason": "Reviewed manually with legal compliance confirmation.",
        },
        headers=headers,
    )
    assert overridden.status_code == 200
    body = overridden.json()
    assert body["state"] == "approved"
    assert body["override_used"] is True
    assert "legal compliance" in body["override_reason"]
    assert any(e["action"] == "approved_with_override" for e in body["history"])
    assert any(cm["comment_type"] == "override" for cm in body["comments"])

    # Test rejection workflow on variation 2
    item2 = c.post(
        "/api/v1/approvals/items",
        json={"queue_id": queue["id"], "variation_id": variations[1]["id"]},
        headers=headers,
    ).json()
    rej = c.post(
        f"/api/v1/approvals/items/{item2['id']}/reject",
        json={"reason": "Unsubstantiated FDA claim violates brand rules."},
        headers=headers,
    )
    assert rej.status_code == 200
    assert rej.json()["state"] == "rejected"


def test_cross_workspace_isolation_and_rbac_on_approvals(
    client: TestClient, db_session: Session
) -> None:
    ca, ws_a, ha, _, vars_a = _bootstrap_with_variations(client.app, "app-a@example.com")
    cb, _, hb, _, _ = _bootstrap_with_variations(client.app, "app-b@example.com")

    queue_a = ca.post("/api/v1/approvals/queues", json={"name": "A Queue"}, headers=ha).json()
    item_a = ca.post(
        "/api/v1/approvals/items",
        json={"queue_id": queue_a["id"], "variation_id": vars_a[0]["id"]},
        headers=ha,
    ).json()

    # Cross-workspace denied with 404
    assert cb.get(f"/api/v1/approvals/queues/{queue_a['id']}", headers=hb).status_code == 404
    assert cb.get(f"/api/v1/approvals/items/{item_a['id']}", headers=hb).status_code == 404
    assert cb.get(f"/api/v1/approvals/items/{item_a['id']}/history", headers=hb).status_code == 404

    # VIEWER cannot approve, reject, request changes, or create queues
    viewer_client = TestClient(client.app)
    v_reg = viewer_client.post(
        "/api/v1/auth/register",
        json={"email": "app-viewer@example.com", "full_name": "Viewer", "password": VALID_PASSWORD},
    ).json()
    viewer_user = db_session.get(User, UUID(v_reg["user"]["id"]))
    assert viewer_user is not None
    db_session.add(
        WorkspaceMember(
            workspace_id=UUID(ws_a),
            user_id=viewer_user.id,
            role=WorkspaceRole.VIEWER.value,
        )
    )
    db_session.commit()

    hv = workspace_headers(viewer_client, ws_a)
    assert (
        viewer_client.get(f"/api/v1/approvals/items/{item_a['id']}", headers=hv).status_code == 200
    )
    assert (
        viewer_client.post(
            f"/api/v1/approvals/items/{item_a['id']}/approve",
            json={"checklist": FULL_CHECKLIST},
            headers=hv,
        ).status_code
        == 403
    )
    assert (
        viewer_client.post(
            f"/api/v1/approvals/items/{item_a['id']}/reject",
            json={"reason": "Should fail"},
            headers=hv,
        ).status_code
        == 403
    )
    assert (
        viewer_client.post(
            "/api/v1/approvals/queues",
            json={"name": "Viewer Queue"},
            headers=hv,
        ).status_code
        == 403
    )
