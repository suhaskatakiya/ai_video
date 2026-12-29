"""Tests for centralized exception formatting."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError, NotFoundError
from app.core.storage import S3ObjectStorageAdapter
from app.main import create_application
from app.modules.ai.schemas import GroundedVariationRequest
from app.modules.ai.service import GeminiCreativeAdapter


def test_404_uses_consistent_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "http_404"
    assert body["error"]["request_id"]


def test_custom_app_exception_handler() -> None:
    app = create_application()

    @app.get("/_test/not-found")
    async def trigger_not_found() -> None:
        raise NotFoundError("Product record missing.", details={"id": "prod_123"})

    test_client = TestClient(app)
    response = test_client.get("/_test/not-found")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["error"]["details"] == {"id": "prod_123"}


async def test_unconfigured_adapters_fail_honestly() -> None:
    settings = Settings(
        gemini_api_key="",
        s3_access_key_id="",
        s3_secret_access_key="",
    )
    gemini = GeminiCreativeAdapter(settings)
    storage = S3ObjectStorageAdapter(settings)

    assert not gemini.is_configured()
    assert not storage.is_configured()

    try:
        await gemini.generate_variations(GroundedVariationRequest(product_name="Ceramic Kettle"))
        raise AssertionError("Expected ExternalServiceUnavailableError for Gemini adapter")
    except ExternalServiceUnavailableError as exc:
        assert exc.details["service"] == "gemini_ai"

    try:
        await storage.create_presigned_download_url(object_key="demo.mp4")
        raise AssertionError("Expected ExternalServiceUnavailableError for S3 adapter")
    except ExternalServiceUnavailableError as exc:
        assert exc.details["service"] == "object_storage_s3"
