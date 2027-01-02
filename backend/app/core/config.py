"""Centralized application configuration powered by pydantic-settings.

All secrets and environment-specific values are loaded from environment
variables or an untracked local `.env` file.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings validated at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "FrameTest AI API"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_version: str = "0.2.0"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["text", "json"] = "text"

    # Server
    host: str = "127.0.0.1"
    port: int = 8000

    # CORS
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Database (PostgreSQL — Phase 2)
    database_url: str = (
        "postgresql+psycopg://frametest:changeme_local_dev@localhost:5432/frametest_ai"
    )
    db_echo: bool = False
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1, le=120)
    db_pool_recycle: int = Field(default=1800, ge=60, le=7200)

    # Auth / JWT (Phase 2)
    jwt_secret_key: str = ""
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_issuer: str = "frametest-ai"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=120)
    refresh_token_expire_days: int = Field(default=14, ge=1, le=90)

    # Cookies & CSRF (Phase 2)
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    auth_cookie_domain: str = ""
    access_cookie_name: str = "ft_access_token"
    refresh_cookie_name: str = "ft_refresh_token"
    csrf_cookie_name: str = "ft_csrf_token"
    csrf_header_name: str = "X-CSRF-Token"

    # Rate Limiting (Phase 2; optional Redis backend in Phase 10 for multi-replica APIs)
    rate_limit_enabled: bool = True
    auth_rate_limit_attempts: int = Field(default=10, ge=1, le=500)
    auth_rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    redis_url: str = ""

    # Google Gemini AI (Phase 4)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_api_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_timeout_seconds: float = Field(default=30.0, ge=5.0, le=120.0)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)
    gemini_retry_backoff_seconds: float = Field(default=0.75, ge=0.05, le=10.0)
    gemini_temperature: float = Field(default=0.4, ge=0.0, le=1.0)

    # S3-Compatible Object Storage (Phase 3)
    storage_provider: Literal["s3", "local_dev"] = "s3"
    s3_endpoint_url: str = ""
    s3_region: str = "us-east-1"
    s3_bucket_name: str = "frametest-media-dev"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_presigned_upload_expires_seconds: int = Field(default=900, ge=60, le=3600)
    s3_presigned_download_expires_seconds: int = Field(default=900, ge=60, le=3600)
    s3_force_path_style: bool = False
    max_video_upload_bytes: int = Field(default=250 * 1024 * 1024, ge=1024)
    max_image_upload_bytes: int = Field(default=15 * 1024 * 1024, ge=1024)

    # Video Engine (Phase 6 — Remotion + FFmpeg)
    video_engine_dir: str = ""
    video_engine_node_path: str = "node"
    video_engine_url: str = "http://127.0.0.1:8090"
    video_engine_callback_secret: str = ""
    video_engine_browser_executable: str = ""
    video_engine_tmp_dir: str = ""
    render_timeout_seconds: int = Field(default=600, ge=30, le=3600)
    render_stale_lock_seconds: int = Field(default=900, ge=60, le=7200)
    render_default_fps: int = Field(default=30, ge=24, le=60)
    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"

    # Billing (Phase 7 — Stripe)
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_starter_price_id: str = ""
    stripe_agency_price_id: str = ""
    stripe_checkout_success_url: str = "http://localhost:3000/settings?billing=success"
    stripe_checkout_cancel_url: str = "http://localhost:3000/settings?billing=cancel"
    stripe_portal_return_url: str = "http://localhost:3000/settings"

    # Worker Concurrency (Phase 7)
    render_worker_concurrency: int = Field(default=1, ge=1, le=8)
    render_worker_poll_interval_seconds: float = Field(default=2.0, ge=0.5, le=60.0)

    @field_validator("api_v1_prefix")
    @classmethod
    def ensure_leading_slash(cls, value: str) -> str:
        cleaned = value.rstrip("/")
        return cleaned if cleaned.startswith("/") else f"/{cleaned}"

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env in {"staging", "production"}

    @property
    def effective_cookie_secure(self) -> bool:
        return True if self.is_production else self.auth_cookie_secure

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def is_s3_configured(self) -> bool:
        return bool(
            self.s3_bucket_name.strip()
            and self.s3_access_key_id.strip()
            and self.s3_secret_access_key.strip()
        )

    @property
    def is_auth_secret_configured(self) -> bool:
        return len(self.jwt_secret_key.strip()) >= 32

    @property
    def is_billing_configured(self) -> bool:
        return bool(self.stripe_secret_key.strip())

    @property
    def is_stripe_webhook_configured(self) -> bool:
        return bool(self.stripe_webhook_secret.strip())

    def price_id_for_plan(self, plan_code: str) -> str | None:
        mapping = {
            "starter": self.stripe_starter_price_id.strip(),
            "agency": self.stripe_agency_price_id.strip(),
        }
        value = mapping.get(plan_code, "")
        return value or None

    def plan_code_for_price_id(self, price_id: str | None) -> str | None:
        if not price_id:
            return None
        cleaned = price_id.strip()
        if self.stripe_starter_price_id.strip() and cleaned == self.stripe_starter_price_id.strip():
            return "starter"
        if self.stripe_agency_price_id.strip() and cleaned == self.stripe_agency_price_id.strip():
            return "agency"
        return None

    def validate_production_settings(self) -> list[str]:
        """Return list of missing mandatory production settings (empty if safe)."""
        if not self.is_production:
            return []
        errors: list[str] = []
        if not self.is_auth_secret_configured:
            errors.append("JWT_SECRET_KEY must be set to at least 32 characters in production.")
        if not self.database_url.startswith("postgresql"):
            errors.append("DATABASE_URL must target PostgreSQL in production.")
        if "changeme" in self.database_url:
            errors.append("DATABASE_URL must not use default placeholder credentials.")
        if not self.auth_cookie_secure:
            errors.append("AUTH_COOKIE_SECURE must be true in production.")
        if not self.is_s3_configured:
            errors.append("S3 storage credentials must be configured in production.")
        return errors

    def integration_status(self, *, database_status: str = "unknown") -> dict[str, str]:
        """Honest readiness snapshot for external dependencies (never exposes secrets)."""
        from app.modules.video_rendering.runner import find_ffmpeg_binary, find_ffprobe_binary

        ve_ready = bool(find_ffmpeg_binary(self) and find_ffprobe_binary(self))
        return {
            "database": database_status,
            "auth_jwt": "configured" if self.is_auth_secret_configured else "not_configured",
            "gemini_ai": "configured" if self.is_gemini_configured else "not_configured",
            "object_storage_s3": "configured" if self.is_s3_configured else "not_configured",
            "video_engine": "ready" if ve_ready else "binaries_missing",
            "billing_stripe": "configured" if self.is_billing_configured else "not_configured",
        }


@lru_cache
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
