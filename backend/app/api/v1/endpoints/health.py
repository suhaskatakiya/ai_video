"""Health and service readiness endpoints with live PostgreSQL probe (no secrets exposed)."""

from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings
from app.db.session import check_database_health

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    phase: str
    timestamp: str
    database_detail: str | None = None
    integrations: dict[str, str]


class IntegrationReadinessItem(BaseModel):
    state: str
    detail: str


class ReadinessResponse(BaseModel):
    status: str
    production_ready: bool
    production_config_issues: list[str]
    timestamp: str
    services: dict[str, IntegrationReadinessItem]


@router.get("/health", response_model=HealthResponse, summary="Check API health and readiness")
async def health_check() -> HealthResponse:
    """Return service status, live PostgreSQL connectivity, and external readiness flags."""
    settings = get_settings()
    db_status, db_detail = check_database_health()
    overall = "ok" if db_status == "connected" else "degraded"
    return HealthResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        phase="Phase 8 — End-to-End QA, Security Hardening & Launch Readiness",
        timestamp=datetime.now(UTC).isoformat(),
        database_detail=db_detail,
        integrations=settings.integration_status(database_status=db_status),
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    summary="Detailed readiness breakdown distinguishing configured vs reachable vs missing",
)
async def readiness_check() -> ReadinessResponse:
    from app.modules.video_rendering.runner import (
        find_browser_executable,
        find_ffmpeg_binary,
        find_ffprobe_binary,
    )

    settings = get_settings()
    db_status, db_detail = check_database_health()
    prod_issues = settings.validate_production_settings()

    ffmpeg_ok = bool(find_ffmpeg_binary(settings))
    ffprobe_ok = bool(find_ffprobe_binary(settings))
    browser_ok = bool(find_browser_executable(settings))

    services: dict[str, IntegrationReadinessItem] = {
        "postgresql": IntegrationReadinessItem(
            state="reachable" if db_status == "connected" else "unavailable",
            detail=db_detail or db_status,
        ),
        "auth_jwt": IntegrationReadinessItem(
            state="configured" if settings.is_auth_secret_configured else "credentials_missing",
            detail=(
                "JWT signing secret meets minimum 32-char length."
                if settings.is_auth_secret_configured
                else "Set JWT_SECRET_KEY (>= 32 chars)."
            ),
        ),
        "gemini_ai": IntegrationReadinessItem(
            state="configured" if settings.is_gemini_configured else "credentials_missing",
            detail=(
                f"API key present for model '{settings.gemini_model}' (live call not probed)."
                if settings.is_gemini_configured
                else "Set GEMINI_API_KEY for live creative generation."
            ),
        ),
        "object_storage_s3": IntegrationReadinessItem(
            state="configured" if settings.is_s3_configured else "credentials_missing",
            detail=(
                "Bucket and access credentials present (live bucket call not probed)."
                if settings.is_s3_configured
                else "Set S3_BUCKET_NAME, S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY."
            ),
        ),
        "stripe_billing": IntegrationReadinessItem(
            state="configured" if settings.is_billing_configured else "credentials_missing",
            detail=(
                "Stripe API key present; webhook secret "
                + ("configured." if settings.is_stripe_webhook_configured else "missing.")
                if settings.is_billing_configured
                else "Set STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, and Price IDs."
            ),
        ),
        "render_engine": IntegrationReadinessItem(
            state="ready" if (ffmpeg_ok and ffprobe_ok and browser_ok) else "unavailable",
            detail=(
                f"ffmpeg={'ok' if ffmpeg_ok else 'missing'}, "
                f"ffprobe={'ok' if ffprobe_ok else 'missing'}, "
                f"browser={'ok' if browser_ok else 'missing'}"
            ),
        ),
    }

    return ReadinessResponse(
        status="ok" if db_status == "connected" else "degraded",
        production_ready=(db_status == "connected" and len(prod_issues) == 0),
        production_config_issues=prod_issues,
        timestamp=datetime.now(UTC).isoformat(),
        services=services,
    )
