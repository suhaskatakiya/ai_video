"""Integration tests for Brands, Products, plan limits, claim guardrails, and isolation."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.workspaces.models import Workspace, WorkspacePlan
from tests.conftest import workspace_headers

VALID_PASSWORD = "StrongPassword!2026"


def _register(app, email: str, name: str, ws_name: str) -> tuple[TestClient, str]:
    c = TestClient(app)
    res = c.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": name,
            "password": VALID_PASSWORD,
            "workspace_name": ws_name,
        },
    )
    assert res.status_code == 201
    return c, res.json()["default_workspace"]["id"]


def test_brand_crud_and_starter_limit(client: TestClient, db_session: Session) -> None:
    _ = db_session
    c, ws_id = _register(client.app, "brand-owner@example.com", "Brand Owner", "Starter WS")
    headers = workspace_headers(c, ws_id)

    # Create first brand succeeds
    create_res = c.post(
        "/api/v1/brands",
        json={
            "name": "Kestrel Homeware",
            "website_url": "https://kestrelhome.com",
            "primary_color": "#111214",
            "secondary_color": "#d94e28",
            "prohibited_claims": ["100% unbreakable"],
        },
        headers=headers,
    )
    assert create_res.status_code == 201
    brand = create_res.json()
    assert brand["primary_color"] == "#111214"
    assert brand["secondary_color"] == "#D94E28"

    # Second brand blocked on Starter plan
    blocked = c.post(
        "/api/v1/brands",
        json={"name": "Second Brand"},
        headers=headers,
    )
    assert blocked.status_code == 402
    assert blocked.json()["error"]["code"] == "quota_exceeded"

    # Update & fetch brand
    upd = c.patch(
        f"/api/v1/brands/{brand['id']}",
        json={"tone_of_voice": "Warm, tactile, understated"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["tone_of_voice"] == "Warm, tactile, understated"

    listing = c.get("/api/v1/brands", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["brand_limit"] == 1
    assert listing.json()["brand_count"] == 1

    # Safe delete succeeds when no dependent products or assets exist
    deleted = c.delete(f"/api/v1/brands/{brand['id']}", headers=headers)
    assert deleted.status_code == 204


def test_agency_plan_supports_multiple_brands(client: TestClient, db_session: Session) -> None:
    c, ws_id = _register(client.app, "agency@example.com", "Agency Lead", "Agency WS")
    ws = db_session.get(Workspace, UUID(ws_id))
    assert ws is not None
    ws.plan = WorkspacePlan.AGENCY.value
    db_session.commit()

    headers = workspace_headers(c, ws_id)
    for name in ("Client Brand One", "Client Brand Two", "Client Brand Three"):
        res = c.post("/api/v1/brands", json={"name": name}, headers=headers)
        assert res.status_code == 201

    listing = c.get("/api/v1/brands", headers=headers).json()
    assert listing["brand_limit"] is None
    assert listing["brand_count"] == 3


def test_brand_validation_rejects_bad_url_and_color(
    client: TestClient, db_session: Session
) -> None:
    _ = db_session
    c, ws_id = _register(client.app, "val-brand@example.com", "Val User", "Val WS")
    headers = workspace_headers(c, ws_id)

    bad_url = c.post(
        "/api/v1/brands",
        json={"name": "Bad URL", "website_url": "ftp://invalid.example"},
        headers=headers,
    )
    assert bad_url.status_code == 422

    bad_color = c.post(
        "/api/v1/brands",
        json={"name": "Bad Color", "primary_color": "red"},
        headers=headers,
    )
    assert bad_color.status_code == 422


def test_product_crud_sku_uniqueness_claims_and_filters(
    client: TestClient, db_session: Session
) -> None:
    _ = db_session
    c, ws_id = _register(client.app, "prod@example.com", "Prod Owner", "Prod WS")
    headers = workspace_headers(c, ws_id)

    brand = c.post(
        "/api/v1/brands",
        json={"name": "Loom Table", "prohibited_claims": ["Unbreakable"]},
        headers=headers,
    ).json()

    # Create product with structured verified facts and approved claims
    prod_res = c.post(
        "/api/v1/products",
        json={
            "brand_id": brand["id"],
            "sku": "LT-KETTLE-01",
            "name": "Ceramic Gooseneck Kettle",
            "category": "Kitchen",
            "current_price": 89.50,
            "currency": "USD",
            "verified_facts": [{"label": "Capacity", "value": "900 ml"}],
            "approved_claims": ["Precision gooseneck spout"],
            "status": "active",
        },
        headers=headers,
    )
    assert prod_res.status_code == 201
    product = prod_res.json()

    # Duplicate SKU in same brand fails (case-insensitive)
    dup = c.post(
        "/api/v1/products",
        json={"brand_id": brand["id"], "sku": "lt-kettle-01", "name": "Dup Kettle"},
        headers=headers,
    )
    assert dup.status_code == 409

    # Conflicting claim against brand prohibited_claims rejected
    conflict = c.post(
        "/api/v1/products",
        json={
            "brand_id": brand["id"],
            "sku": "LT-BOWL-01",
            "name": "Stoneware Bowl",
            "approved_claims": ["unbreakable"],
        },
        headers=headers,
    )
    assert conflict.status_code == 400
    assert conflict.json()["error"]["code"] == "conflicting_claims"

    # Safe brand deletion blocked while product exists
    blocked_del = c.delete(f"/api/v1/brands/{brand['id']}", headers=headers)
    assert blocked_del.status_code == 409

    # Filtering by status and search
    by_status = c.get("/api/v1/products?status=active", headers=headers).json()
    assert len(by_status) == 1
    by_search = c.get("/api/v1/products?search=Gooseneck", headers=headers).json()
    assert len(by_search) == 1
    none_found = c.get("/api/v1/products?status=archived", headers=headers).json()
    assert len(none_found) == 0

    # Update & delete product, then delete brand succeeds
    upd = c.patch(
        f"/api/v1/products/{product['id']}",
        json={"status": "archived"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "archived"

    assert c.delete(f"/api/v1/products/{product['id']}", headers=headers).status_code == 204
    assert c.delete(f"/api/v1/brands/{brand['id']}", headers=headers).status_code == 204


def test_cross_workspace_brand_and_product_isolation(
    client: TestClient, db_session: Session
) -> None:
    _ = db_session
    ca, ws_a = _register(client.app, "iso-a@example.com", "Alice", "WS Alpha")
    cb, ws_b = _register(client.app, "iso-b@example.com", "Bob", "WS Beta")

    brand_a = ca.post(
        "/api/v1/brands", json={"name": "Alpha Brand"}, headers=workspace_headers(ca, ws_a)
    ).json()
    prod_a = ca.post(
        "/api/v1/products",
        json={"brand_id": brand_a["id"], "sku": "A-001", "name": "Alpha Mug"},
        headers=workspace_headers(ca, ws_a),
    ).json()

    hb = workspace_headers(cb, ws_b)
    # Tenant B cannot read/update/delete Tenant A's brand or product
    assert cb.get(f"/api/v1/brands/{brand_a['id']}", headers=hb).status_code == 404
    assert cb.get(f"/api/v1/products/{prod_a['id']}", headers=hb).status_code == 404
    # Tenant B cannot attach a product to Tenant A's brand
    cross = cb.post(
        "/api/v1/products",
        json={"brand_id": brand_a["id"], "sku": "STOLEN-1", "name": "Hijack"},
        headers=hb,
    )
    assert cross.status_code == 404
