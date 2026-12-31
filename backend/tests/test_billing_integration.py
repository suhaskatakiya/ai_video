"""Phase 7 integration tests: Stripe checkout, portal, webhooks, idempotency, and entitlements."""

import json
import time
from typing import Any
from uuid import UUID

import stripe
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.billing.models import BillingCustomer, StripeWebhookEvent, Subscription
from app.modules.billing.stripe_client import StripeProvider, get_stripe_provider
from app.modules.brands.models import Brand
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole
from tests.conftest import workspace_headers

VALID_PASSWORD = "StrongPassword!2026"
PRICE_STARTER = "price_test_starter_monthly"
PRICE_AGENCY = "price_test_agency_monthly"
WEBHOOK_SECRET = "whsec_test_phase7_local_secret"


class FakeStripeProvider(StripeProvider):
    """Deterministic Stripe test adapter verifying exact server parameters and signatures."""

    def __init__(self, *, configured: bool = True) -> None:
        self.configured = configured
        self.customers_created: list[dict[str, Any]] = []
        self.checkouts_created: list[dict[str, Any]] = []
        self.subscriptions_by_id: dict[str, dict[str, Any]] = {}
        self.valid_signature = "t=1,v1=valid_test_sig"

    def is_configured(self) -> bool:
        return self.configured

    def create_customer(
        self, *, email: str | None, name: str, metadata: dict[str, str]
    ) -> dict[str, Any]:
        cid = f"cus_test_{len(self.customers_created) + 1}"
        rec = {"id": cid, "email": email, "name": name, "metadata": metadata}
        self.customers_created.append(rec)
        return rec

    def create_checkout_session(
        self,
        *,
        customer_id: str,
        price_id: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, str],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        sid = f"cs_test_{len(self.checkouts_created) + 1}"
        rec = {
            "id": sid,
            "url": f"https://checkout.stripe.com/pay/{sid}",
            "customer_id": customer_id,
            "price_id": price_id,
            "success_url": success_url,
            "cancel_url": cancel_url,
            "metadata": metadata,
            "idempotency_key": idempotency_key,
        }
        self.checkouts_created.append(rec)
        return rec

    def create_portal_session(self, *, customer_id: str, return_url: str) -> dict[str, Any]:
        return {"url": f"https://billing.stripe.com/portal/{customer_id}?return={return_url}"}

    def retrieve_subscription(self, *, subscription_id: str) -> dict[str, Any]:
        return self.subscriptions_by_id[subscription_id]

    def construct_webhook_event(
        self, *, payload: bytes, sig_header: str, webhook_secret: str
    ) -> dict[str, Any]:
        if sig_header != self.valid_signature or webhook_secret != WEBHOOK_SECRET:
            raise stripe.SignatureVerificationError("Invalid signature", sig_header)
        return json.loads(payload.decode("utf-8"))


def _configure_stripe_env(monkeypatch) -> None:
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_fake_unit_key")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", WEBHOOK_SECRET)
    monkeypatch.setenv("STRIPE_STARTER_PRICE_ID", PRICE_STARTER)
    monkeypatch.setenv("STRIPE_AGENCY_PRICE_ID", PRICE_AGENCY)
    get_settings.cache_clear()


def _register_workspace(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Billing User", "password": VALID_PASSWORD},
    )
    assert res.status_code == 201
    ws_id = res.json()["default_workspace"]["id"]
    return ws_id, workspace_headers(client, ws_id)


def _sub_payload(
    *,
    sub_id: str,
    customer_id: str,
    ws_id: str,
    price_id: str,
    status: str,
    plan_code: str,
    period_start: int = 1735689600,
    period_end: int = 1738368000,
) -> dict[str, Any]:
    return {
        "id": sub_id,
        "customer": customer_id,
        "status": status,
        "current_period_start": period_start,
        "current_period_end": period_end,
        "cancel_at_period_end": False,
        "canceled_at": None,
        "metadata": {"workspace_id": ws_id, "plan_code": plan_code},
        "items": {
            "data": [
                {
                    "price": {
                        "id": price_id,
                        "recurring": {"interval": "month"},
                    }
                }
            ]
        },
    }


def _send_webhook(client: TestClient, event: dict[str, Any], sig: str = "t=1,v1=valid_test_sig"):
    return client.post(
        "/api/v1/billing/webhook",
        content=json.dumps(event).encode("utf-8"),
        headers={"Content-Type": "application/json", "Stripe-Signature": sig},
    )


def test_checkout_price_mapping_customer_reuse_portal_and_rbac(
    client: TestClient, monkeypatch, db_session: Session
) -> None:
    _configure_stripe_env(monkeypatch)
    fake = FakeStripeProvider()
    client.app.dependency_overrides[get_stripe_provider] = lambda: fake

    ws_id, headers = _register_workspace(client, "owner-billing@example.com")

    # Summary reports configured keys and live Starter usage
    summary = client.get("/api/v1/billing/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["stripe_configured"] is True
    assert summary.json()["current_plan"] == "starter"
    assert summary.json()["usage"]["exports_limit"] == 12
    assert summary.json()["usage"]["brands_limit"] == 1

    # Client cannot spoof price_id — server maps strictly to STRIPE_AGENCY_PRICE_ID
    r1 = client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "agency", "price_id": "price_evil_free"},
        headers=headers,
    )
    assert r1.status_code == 201, r1.text
    assert len(fake.customers_created) == 1
    assert fake.checkouts_created[0]["price_id"] == PRICE_AGENCY
    assert fake.checkouts_created[0]["metadata"]["workspace_id"] == ws_id

    # Second checkout reuses existing Stripe customer (no duplicate customer created)
    r2 = client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "starter"},
        headers=headers,
    )
    assert r2.status_code == 201
    assert len(fake.customers_created) == 1

    # Customer Portal session works
    portal = client.post("/api/v1/billing/portal", headers=headers)
    assert portal.status_code == 200
    assert portal.json()["portal_url"].startswith("https://billing.stripe.com/portal/cus_test_1")

    # VIEWER and EDITOR cannot initiate checkout or portal
    c_viewer = TestClient(client.app)
    c_viewer.post(
        "/api/v1/auth/register",
        json={
            "email": "viewer-bill@example.com",
            "full_name": "Viewer",
            "password": VALID_PASSWORD,
        },
    )
    viewer_user = db_session.execute(
        select(User).where(User.email == "viewer-bill@example.com")
    ).scalar_one()
    db_session.add(
        WorkspaceMember(
            workspace_id=UUID(ws_id), user_id=viewer_user.id, role=WorkspaceRole.VIEWER.value
        )
    )
    db_session.commit()
    hv = workspace_headers(c_viewer, ws_id)
    assert (
        c_viewer.post("/api/v1/billing/checkout", json={"plan_code": "agency"}, headers=hv)
        .status_code
        == 403
    )
    assert c_viewer.post("/api/v1/billing/portal", headers=hv).status_code == 403

    get_settings.cache_clear()


def test_webhook_signature_idempotency_out_of_order_and_entitlement_sync(
    client: TestClient, monkeypatch, db_session: Session
) -> None:
    _configure_stripe_env(monkeypatch)
    fake = FakeStripeProvider()
    client.app.dependency_overrides[get_stripe_provider] = lambda: fake

    ws_id, headers = _register_workspace(client, "webhook@example.com")
    client.post("/api/v1/billing/checkout", json={"plan_code": "agency"}, headers=headers)
    cust = db_session.execute(
        select(BillingCustomer).where(BillingCustomer.workspace_id == UUID(ws_id))
    ).scalar_one()

    # Invalid signature rejected
    bad = _send_webhook(
        client,
        {"id": "evt_bad", "type": "customer.subscription.created", "data": {"object": {}}},
        sig="t=1,v1=tampered",
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "invalid_webhook_signature"

    now_ts = int(time.time())
    sub_obj = _sub_payload(
        sub_id="sub_test_1",
        customer_id=cust.stripe_customer_id,
        ws_id=ws_id,
        price_id=PRICE_AGENCY,
        status="active",
        plan_code="agency",
    )
    fake.subscriptions_by_id["sub_test_1"] = sub_obj

    # 1. checkout.session.completed activates Agency entitlements
    evt1 = {
        "id": "evt_checkout_1",
        "type": "checkout.session.completed",
        "created": now_ts,
        "data": {
            "object": {
                "id": "cs_1",
                "customer": cust.stripe_customer_id,
                "subscription": "sub_test_1",
                "metadata": {"workspace_id": ws_id, "plan_code": "agency"},
            }
        },
    }
    ack1 = _send_webhook(client, evt1)
    assert ack1.status_code == 200
    assert ack1.json()["status"] == "processed"

    ws = db_session.get(Workspace, UUID(ws_id))
    assert ws is not None and ws.plan == "agency"

    # Agency entitlement verified via real Brand API (> 1 brand allowed!)
    b1 = client.post("/api/v1/brands", json={"name": "Brand One"}, headers=headers)
    b2 = client.post("/api/v1/brands", json={"name": "Brand Two"}, headers=headers)
    assert b1.status_code == 201
    assert b2.status_code == 201

    # Duplicate checkout blocked while subscription is active
    dup_co = client.post("/api/v1/billing/checkout", json={"plan_code": "agency"}, headers=headers)
    assert dup_co.status_code == 409

    # 2. Duplicate webhook event is idempotent
    dup_evt = _send_webhook(client, evt1)
    assert dup_evt.status_code == 200
    assert dup_evt.json()["status"] == "duplicate"

    # 3. invoice.payment_failed -> past_due grace period (no data deleted)
    fail_evt = {
        "id": "evt_fail_1",
        "type": "invoice.payment_failed",
        "created": now_ts + 10,
        "data": {"object": {"customer": cust.stripe_customer_id, "subscription": "sub_test_1"}},
    }
    assert _send_webhook(client, fail_evt).json()["status"] == "processed"
    sub = db_session.execute(
        select(Subscription).where(Subscription.workspace_id == UUID(ws_id))
    ).scalar_one()
    db_session.refresh(sub)
    assert sub.status == "past_due"
    summary = client.get("/api/v1/billing/summary", headers=headers).json()
    assert summary["entitlement_state"] == "grace_period"

    # 4. Out-of-order older event MUST NOT overwrite newer status
    stale_evt = {
        "id": "evt_stale_old",
        "type": "customer.subscription.updated",
        "created": now_ts - 100,
        "data": {"object": {**sub_obj, "status": "active"}},
    }
    stale_ack = _send_webhook(client, stale_evt)
    assert stale_ack.status_code == 200
    assert "out-of-order" in (stale_ack.json()["summary"] or "").lower()
    db_session.refresh(sub)
    assert sub.status == "past_due"

    # 5. invoice.paid restores active status
    paid_evt = {
        "id": "evt_paid_1",
        "type": "invoice.paid",
        "created": now_ts + 20,
        "data": {"object": {"customer": cust.stripe_customer_id, "subscription": "sub_test_1"}},
    }
    assert _send_webhook(client, paid_evt).json()["status"] == "processed"
    db_session.refresh(sub)
    assert sub.status == "active"

    # 6. customer.subscription.deleted reverts to starter WITHOUT deleting existing brands
    del_evt = {
        "id": "evt_del_1",
        "type": "customer.subscription.deleted",
        "created": now_ts + 30,
        "data": {"object": {**sub_obj, "status": "canceled"}},
    }
    assert _send_webhook(client, del_evt).json()["status"] == "processed"
    db_session.refresh(ws)
    assert ws.plan == "starter"
    brands_count = len(
        db_session.execute(select(Brand).where(Brand.workspace_id == UUID(ws_id))).scalars().all()
    )
    assert brands_count == 2  # Customer data preserved!

    # Verify webhook event ledger saved every processed event ID
    recorded = db_session.execute(select(StripeWebhookEvent)).scalars().all()
    assert len(recorded) == 5

    get_settings.cache_clear()


def test_unconfigured_stripe_fails_honestly_and_cross_workspace_isolated(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setenv("STRIPE_SECRET_KEY", "")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "")
    get_settings.cache_clear()
    client.app.dependency_overrides[get_stripe_provider] = lambda: FakeStripeProvider(
        configured=False
    )

    _, headers = _register_workspace(client, "unconf@example.com")
    summary = client.get("/api/v1/billing/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["stripe_configured"] is False

    co = client.post("/api/v1/billing/checkout", json={"plan_code": "starter"}, headers=headers)
    assert co.status_code == 503

    # Cross-workspace summary returns 404
    c2 = TestClient(client.app)
    _, _ = _register_workspace(c2, "other-ws@example.com")
    cross = c2.get(
        "/api/v1/billing/summary", headers={"X-Workspace-ID": headers["X-Workspace-ID"]}
    )
    assert cross.status_code == 404

    get_settings.cache_clear()
