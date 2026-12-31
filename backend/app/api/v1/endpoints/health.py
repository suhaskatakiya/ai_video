"""Health and service readiness endpoint with live PostgreSQL probe."""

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
        phase="Phase 7 — Stripe Billing, Creative Analytics & Deployment Readiness",
        timestamp=datetime.now(UTC).isoformat(),
        database_detail=db_detail,
        integrations=settings.integration_status(database_status=db_status),
    )
