"""Centralized application exceptions and FastAPI exception handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppException(Exception):
    """Base domain/application exception mapped to a consistent JSON error payload."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "application_error",
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}
        self.headers = headers or {}


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found.", details: dict[str, Any] | None = None):
        super().__init__(
            message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="not_found",
            details=details,
        )


class ConflictError(AppException):
    def __init__(self, message: str = "Resource conflict.", details: dict[str, Any] | None = None):
        super().__init__(
            message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="conflict",
            details=details,
        )


class UnauthorizedError(AppException):
    def __init__(self, message: str = "Authentication required.", error_code: str = "unauthorized"):
        super().__init__(
            message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code=error_code,
            headers={"WWW-Authenticate": "Bearer"},
        )


class ForbiddenError(AppException):
    def __init__(self, message: str = "Insufficient permissions.", error_code: str = "forbidden"):
        super().__init__(
            message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code=error_code,
        )


class RateLimitExceededError(AppException):
    def __init__(self, retry_after_seconds: int = 60):
        super().__init__(
            "Too many requests. Please wait before trying again.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_code="rate_limit_exceeded",
            details={"retry_after_seconds": retry_after_seconds},
            headers={"Retry-After": str(retry_after_seconds)},
        )


class QuotaExceededError(AppException):
    def __init__(
        self,
        message: str = "Plan quota exceeded.",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(
            message,
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            error_code="quota_exceeded",
            details=details,
        )


class ServiceNotImplementedError(AppException):
    def __init__(self, message: str, *, planned_phase: str):
        super().__init__(
            message,
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            error_code="not_implemented",
            details={"planned_phase": planned_phase},
        )


class ExternalServiceUnavailableError(AppException):
    def __init__(self, service_name: str, message: str | None = None):
        super().__init__(
            message or f"External service '{service_name}' is not configured or unavailable.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="external_service_unavailable",
            details={"service": service_name},
        )


def _error_payload(
    *,
    error_code: str,
    message: str,
    request: Request,
    details: dict[str, Any] | list[Any] | None = None,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    payload: dict[str, Any] = {
        "error": {
            "code": error_code,
            "message": message,
            "request_id": request_id,
        }
    }
    if details:
        payload["error"]["details"] = details
    return payload


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent JSON error handlers to the FastAPI application."""

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        logger.warning("AppException [%s]: %s", exc.error_code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            content=_error_payload(
                error_code=exc.error_code,
                message=exc.message,
                request=request,
                details=exc.details,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                error_code=f"http_{exc.status_code}",
                message=str(exc.detail),
                request=request,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_exception(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Sanitize validation errors so raw input values (e.g., passwords) are never echoed back.
        sanitized_errors = [
            {"loc": err.get("loc", []), "msg": err.get("msg", ""), "type": err.get("type", "")}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_payload(
                error_code="validation_error",
                message="Request validation failed.",
                request=request,
                details={"fields": sanitized_errors},
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                error_code="internal_server_error",
                message="An unexpected error occurred.",
                request=request,
            ),
        )
