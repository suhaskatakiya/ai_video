"""Tests verifying all 12 domain module routers and commercial offer definitions."""

import pytest
from fastapi.testclient import TestClient

EXPECTED_MODULES = [
    ("auth", "auth", "active"),
    ("users", "users", "active"),
    ("workspaces", "workspaces", "active"),
    ("brands", "brands", "scaffolded"),
    ("products", "products", "scaffolded"),
    ("assets", "assets", "scaffolded"),
    ("ai", "ai", "scaffolded"),
    ("video-rendering", "video_rendering", "scaffolded"),
    ("approvals", "approvals", "scaffolded"),
    ("exports", "exports", "scaffolded"),
    ("analytics", "analytics", "scaffolded"),
    ("billing", "billing", "scaffolded"),
]


@pytest.mark.parametrize(("route_slug", "module_name", "expected_status"), EXPECTED_MODULES)
def test_module_status_endpoint(
    client: TestClient,
    route_slug: str,
    module_name: str,
    expected_status: str,
) -> None:
    response = client.get(f"/api/v1/{route_slug}/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["module"] == module_name
    assert payload["status"] == expected_status
    assert payload["planned_phase"].startswith("Phase ")


def test_billing_plan_catalog_matches_commercial_offer(client: TestClient) -> None:
    response = client.get("/api/v1/billing/plans")
    assert response.status_code == 200
    plans = {plan["code"]: plan for plan in response.json()["plans"]}
    assert "starter" in plans
    assert plans["starter"]["brands_limit"] == 1
    assert plans["starter"]["monthly_captioned_exports"] == 12
    assert plans["starter"]["monthly_creative_briefs"] == 3
    assert plans["starter"]["approval_queues"] == 1
    assert "agency" in plans
    assert plans["agency"]["availability"] == "coming_soon"
    assert plans["agency"]["approval_queues"] == 5
