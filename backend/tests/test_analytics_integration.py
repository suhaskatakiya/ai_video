"""Phase 7 integration tests: Meta CSV import, KPI math, deduplication, comparison & isolation."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.ai.provider import DeterministicMockCreativeProvider, get_creative_ai_provider
from app.modules.users.models import User
from app.modules.workspaces.models import WorkspaceMember, WorkspaceRole
from tests.conftest import workspace_headers

VALID_PASSWORD = "StrongPassword!2026"

SAMPLE_META_CSV = (
    "Reporting starts,Reporting ends,Campaign name,Ad ID,Ad name,"
    "Amount spent (USD),Impressions,Reach,Link clicks,Clicks (all),"
    "3-second video plays,Purchases,Purchases conversion value\n"
    '2026-12-01,2026-12-07,Winter Launch,ad_101,Carafe Hook A,"$100.00",'
    '5000,4200,150,200,1800,5,"$450.00"\n'
    '2026-12-01,2026-12-07,Winter Launch,ad_102,Carafe Hook B,"$100.00",'
    '5000,4100,100,140,1400,2,"$160.00"\n'
    '2026-12-01,2026-12-07,Winter Launch,ad_103,Carafe Hook C,"$20.00",'
    "400,380,10,12,120,,\n"
)


def _bootstrap_brief_with_variations(app, email: str):
    app.dependency_overrides[get_creative_ai_provider] = (
        lambda: DeterministicMockCreativeProvider()
    )
    c = TestClient(app)
    reg = c.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Analytics Owner", "password": VALID_PASSWORD},
    ).json()
    ws_id = reg["default_workspace"]["id"]
    headers = workspace_headers(c, ws_id)

    brand = c.post("/api/v1/brands", json={"name": "Nordic Home"}, headers=headers).json()
    product = c.post(
        "/api/v1/products",
        json={
            "brand_id": brand["id"],
            "sku": "NRD-10",
            "name": "Stoneware Mug Set",
            "verified_facts": [{"label": "Set", "value": "4 mugs"}],
            "approved_claims": ["Dishwasher safe stoneware"],
        },
        headers=headers,
    ).json()
    brief = c.post(
        "/api/v1/ai/briefs",
        json={
            "brand_id": brand["id"],
            "product_id": product["id"],
            "title": "Winter Mug Test",
            "campaign_objective": "Conversions",
        },
        headers=headers,
    ).json()
    gen = c.post(f"/api/v1/ai/briefs/{brief['id']}/generate", headers=headers).json()
    return c, ws_id, headers, brand, product, brief, gen["variations"]


def test_meta_csv_preview_import_kpis_comparison_and_insights(client: TestClient) -> None:
    c, _, headers, _, product, brief, variations = _bootstrap_brief_with_variations(
        client.app, "analytics-kpi@example.com"
    )
    v1, v2, v3 = variations

    # Preview detects Meta columns and distinct Ad IDs
    prev = c.post(
        "/api/v1/analytics/imports/preview",
        json={"filename": "meta_export.csv", "csv_content": SAMPLE_META_CSV},
        headers=headers,
    )
    assert prev.status_code == 200, prev.text
    p = prev.json()
    assert p["total_rows"] == 3
    assert p["suggested_mapping"]["reporting_date"] == "Reporting starts"
    assert p["suggested_mapping"]["spend"] == "Amount spent (USD)"
    assert p["suggested_mapping"]["link_clicks"] == "Link clicks"
    assert p["distinct_ad_identifiers"] == ["ad_101", "ad_102", "ad_103"]

    # Import with explicit Ad ID -> variation mapping
    imp = c.post(
        "/api/v1/analytics/imports",
        json={
            "filename": "meta_export.csv",
            "csv_content": SAMPLE_META_CSV,
            "default_currency": "USD",
            "column_mapping": p["suggested_mapping"],
            "ad_identifier_map": {
                "ad_101": {"variation_id": v1["id"]},
                "ad_102": {"variation_id": v2["id"]},
                "ad_103": {"variation_id": v3["id"]},
            },
        },
        headers=headers,
    )
    assert imp.status_code == 201, imp.text
    imp_body = imp.json()
    assert imp_body["status"] == "completed"
    assert imp_body["imported_rows"] == 3
    assert imp_body["error_rows"] == 0

    # Overview exact math: spend=220, impr=10400, link_clicks=260, conv=7, rev=610
    ov = c.get("/api/v1/analytics/overview", headers=headers).json()
    assert ov["has_data"] is True
    assert ov["currency"] == "USD"
    assert ov["mixed_currencies"] is False
    assert ov["totals"]["spend"] == 220.0
    assert ov["totals"]["impressions"] == 10400
    assert ov["totals"]["link_clicks"] == 260
    assert ov["totals"]["conversions"] == 7
    assert ov["calculated"]["ctr_percent"] == 2.5
    assert round(ov["calculated"]["cpc"], 4) == round(220.0 / 260, 4)
    assert round(ov["calculated"]["roas"], 4) == round(610.0 / 220.0, 4)

    # Creative comparison + deterministic insights (no AI speculation)
    cmp_res = c.get(
        f"/api/v1/analytics/creative-comparison?creative_brief_id={brief['id']}",
        headers=headers,
    )
    assert cmp_res.status_code == 200
    cmp = cmp_res.json()
    assert len(cmp["variations"]) == 3
    insight_kinds = {i["kind"] for i in cmp["insights"]}
    assert "insufficient_impressions" in insight_kinds  # V3 has 400 < 1000
    assert "higher_ctr" in insight_kinds  # V1 3.00% > V2 2.00%
    assert "lower_cpc" in insight_kinds
    assert "lower_cpa" in insight_kinds
    assert "higher_roas" in insight_kinds

    # Missing conversions on V3 stay None (not fabricated 0)
    v3_detail = c.get(f"/api/v1/analytics/variations/{v3['id']}", headers=headers).json()
    assert v3_detail["summary"]["totals"]["conversions"] is None
    assert v3_detail["summary"]["calculated"]["cpa"] is None
    assert v3_detail["summary"]["calculated"]["roas"] is None

    # Product endpoint & pagination work
    prod_an = c.get(f"/api/v1/analytics/products/{product['id']}", headers=headers)
    assert prod_an.status_code == 200
    assert prod_an.json()["totals"]["impressions"] == 10400

    paged = c.get("/api/v1/analytics/variations?page=1&page_size=2", headers=headers).json()
    assert paged["total"] == 3
    assert len(paged["items"]) == 2

    # Date filter excludes out-of-window rows
    empty = c.get(
        "/api/v1/analytics/overview?start_date=2027-01-01&end_date=2027-01-31",
        headers=headers,
    ).json()
    assert empty["has_data"] is False
    assert empty["calculated"]["ctr_percent"] is None


def test_duplicate_prevention_reimport_update_and_bad_row_validation(client: TestClient) -> None:
    c, _, headers, _, _, _, variations = _bootstrap_brief_with_variations(
        client.app, "analytics-dedupe@example.com"
    )
    v1 = variations[0]
    mapping = {
        "reporting_date": "Day",
        "external_ad_id": "Ad ID",
        "spend": "Amount spent (EUR)",
        "impressions": "Impressions",
        "link_clicks": "Link clicks",
    }
    csv_v1 = (
        "Day,Ad ID,Amount spent (EUR),Impressions,Link clicks\n"
        "2026-12-01,ad_z,50.00,0,0\n"
    )
    r1 = c.post(
        "/api/v1/analytics/imports",
        json={
            "filename": "zero_denom.csv",
            "csv_content": csv_v1,
            "default_currency": "EUR",
            "column_mapping": mapping,
            "ad_identifier_map": {"ad_z": {"variation_id": v1["id"]}},
        },
        headers=headers,
    )
    assert r1.status_code == 201
    assert r1.json()["currency"] == "EUR"

    # Zero denominators must safely return None (no division by zero!)
    ov = c.get("/api/v1/analytics/overview", headers=headers).json()
    assert ov["calculated"]["ctr_percent"] is None
    assert ov["calculated"]["cpc"] is None
    assert ov["calculated"]["cpm"] is None

    # Exact duplicate file rejected with 409
    dup = c.post(
        "/api/v1/analytics/imports",
        json={
            "filename": "zero_denom.csv",
            "csv_content": csv_v1,
            "default_currency": "EUR",
            "column_mapping": mapping,
            "ad_identifier_map": {"ad_z": {"variation_id": v1["id"]}},
        },
        headers=headers,
    )
    assert dup.status_code == 409

    # Corrected file with same dedupe key updates row instead of duplicating
    csv_v2 = (
        "Day,Ad ID,Amount spent (EUR),Impressions,Link clicks\n"
        "2026-12-01,ad_z,75.00,1500,30\n"
    )
    r2 = c.post(
        "/api/v1/analytics/imports",
        json={
            "filename": "zero_denom_corrected.csv",
            "csv_content": csv_v2,
            "default_currency": "EUR",
            "column_mapping": mapping,
            "ad_identifier_map": {"ad_z": {"variation_id": v1["id"]}},
        },
        headers=headers,
    )
    assert r2.status_code == 201
    assert r2.json()["updated_rows"] == 1
    assert r2.json()["imported_rows"] == 0

    ov2 = c.get("/api/v1/analytics/overview", headers=headers).json()
    assert ov2["totals"]["spend"] == 75.0
    assert ov2["totals"]["snapshot_count"] == 1

    # Unmapped rows & negative spend & bad date rejected at row level (no guessing!)
    bad_csv = (
        "Day,Ad ID,Amount spent (EUR),Impressions,Link clicks\n"
        "2026-12-02,unmapped_ad,10.00,500,5\n"
        "2026-12-03,ad_z,-5.00,500,5\n"
        "not-a-date,ad_z,10.00,500,5\n"
    )
    r_bad = c.post(
        "/api/v1/analytics/imports",
        json={
            "filename": "bad_rows.csv",
            "csv_content": bad_csv,
            "default_currency": "EUR",
            "column_mapping": mapping,
            "ad_identifier_map": {"ad_z": {"variation_id": v1["id"]}},
        },
        headers=headers,
    )
    assert r_bad.status_code == 201
    assert r_bad.json()["status"] == "failed"
    assert r_bad.json()["error_rows"] == 3


def test_mixed_currencies_isolation_and_viewer_rbac(
    client: TestClient, db_session: Session
) -> None:
    c, ws_id, headers, _, _, _, variations = _bootstrap_brief_with_variations(
        client.app, "analytics-sec@example.com"
    )
    v1 = variations[0]
    csv_mixed = (
        "Day,Ad ID,Currency,Spend,Impressions,Link clicks\n"
        "2026-12-01,ad_usd,USD,100.00,2000,40\n"
        "2026-12-01,ad_eur,EUR,100.00,2000,40\n"
    )
    imp = c.post(
        "/api/v1/analytics/imports",
        json={
            "filename": "mixed.csv",
            "csv_content": csv_mixed,
            "default_currency": "USD",
            "column_mapping": {
                "reporting_date": "Day",
                "external_ad_id": "Ad ID",
                "currency": "Currency",
                "spend": "Spend",
                "impressions": "Impressions",
                "link_clicks": "Link clicks",
            },
            "ad_identifier_map": {
                "ad_usd": {"variation_id": v1["id"]},
                "ad_eur": {"variation_id": v1["id"]},
            },
        },
        headers=headers,
    ).json()
    ov = c.get("/api/v1/analytics/overview", headers=headers).json()
    assert ov["mixed_currencies"] is True
    assert ov["calculated"]["cpc"] is None
    assert ov["calculated"]["cpm"] is None

    # Cross-tenant access blocked (404)
    cb = TestClient(client.app)
    reg_b = cb.post(
        "/api/v1/auth/register",
        json={
            "email": "tenant-b-an@example.com",
            "full_name": "Tenant B",
            "password": VALID_PASSWORD,
        },
    ).json()
    hb = workspace_headers(cb, reg_b["default_workspace"]["id"])
    assert cb.get(f"/api/v1/analytics/imports/{imp['id']}", headers=hb).status_code == 404
    assert cb.get(f"/api/v1/analytics/variations/{v1['id']}", headers=hb).status_code == 404

    # VIEWER cannot import CSVs (403)
    cv = TestClient(client.app)
    cv.post(
        "/api/v1/auth/register",
        json={"email": "viewer-an@example.com", "full_name": "Viewer", "password": VALID_PASSWORD},
    )
    vu = db_session.execute(select(User).where(User.email == "viewer-an@example.com")).scalar_one()
    db_session.add(
        WorkspaceMember(workspace_id=UUID(ws_id), user_id=vu.id, role=WorkspaceRole.VIEWER.value)
    )
    db_session.commit()
    hv = workspace_headers(cv, ws_id)
    assert cv.get("/api/v1/analytics/overview", headers=hv).status_code == 200
    assert (
        cv.post(
            "/api/v1/analytics/imports/preview",
            json={"filename": "x.csv", "csv_content": "Day,Spend,Impressions\n2026-12-01,1,10\n"},
            headers=hv,
        ).status_code
        == 403
    )
