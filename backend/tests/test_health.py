"""Tests for root, health (with live PostgreSQL probe), and OpenAPI docs endpoints."""

from fastapi.testclient import TestClient


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "FrameTest AI API"
    assert body["health"] == "/api/v1/health"
    assert body["docs"] == "/api/v1/docs"


def test_health_endpoint_reports_real_postgres(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    assert "X-Process-Time-Ms" in response.headers
    body = response.json()
    assert body["status"] == "ok"
    assert body["phase"].startswith("Phase 5")
    assert body["integrations"]["database"] == "connected"
    assert body["integrations"]["auth_jwt"] == "configured"
    assert body["integrations"]["video_engine"] == "planned_phase_6"


def test_openapi_docs_load(client: TestClient) -> None:
    docs_response = client.get("/api/v1/docs")
    assert docs_response.status_code == 200
    schema_response = client.get("/api/v1/openapi.json")
    assert schema_response.status_code == 200
    schema = schema_response.json()
    assert schema["info"]["title"] == "FrameTest AI API"
    assert "/api/v1/auth/register" in schema["paths"]
    assert "/api/v1/auth/login" in schema["paths"]
    assert "/api/v1/workspaces" in schema["paths"]
