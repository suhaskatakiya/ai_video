"""FastAPI application entry point for FrameTest AI."""

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Startup and shutdown hooks."""
    settings = get_settings()
    prod_errors = settings.validate_production_settings()
    if prod_errors:
        joined = "; ".join(prod_errors)
        raise RuntimeError(f"Unsafe production configuration: {joined}")
    logger.info(
        "Starting %s v%s (env=%s, api_prefix=%s)",
        settings.app_name,
        settings.app_version,
        settings.app_env,
        settings.api_v1_prefix,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_application() -> FastAPI:
    """Application factory enabling clean testing and multiple deployment profiles."""
    settings = get_settings()
    configure_logging(log_level=settings.log_level, log_format=settings.log_format)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Multi-tenant SaaS API for FrameTest AI — generate, review, approve, and test "
            "authentic video advertisement variations from existing product demo footage."
        ),
        docs_url=f"{settings.api_v1_prefix}/docs",
        redoc_url=f"{settings.api_v1_prefix}/redoc",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    # CORS middleware
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request ID and latency header middleware
    @application.middleware("http")
    async def attach_request_context(request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        response: Response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith(settings.api_v1_prefix):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    # Centralized exception handling
    register_exception_handlers(application)

    # Root info endpoint
    @application.get("/", tags=["Root"], summary="API entry summary")
    async def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "health": f"{settings.api_v1_prefix}/health",
            "docs": f"{settings.api_v1_prefix}/docs",
        }

    # Versioned API routes
    application.include_router(api_v1_router, prefix=settings.api_v1_prefix)

    return application


app = create_application()
