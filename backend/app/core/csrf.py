"""Double-submit CSRF protection helpers for cookie-authenticated endpoints."""

from fastapi import Request

from app.core.config import Settings
from app.core.exceptions import ForbiddenError
from app.core.security import verify_csrf_token

STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def is_using_cookie_auth(request: Request, settings: Settings) -> bool:
    """Return True when the request authenticates via cookies rather than Bearer header."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return False
    return bool(
        request.cookies.get(settings.access_cookie_name)
        or request.cookies.get(settings.refresh_cookie_name)
    )


def enforce_csrf_for_cookies(request: Request, settings: Settings) -> None:
    """Enforce matching CSRF cookie and header on cookie-authenticated mutations."""
    if request.method.upper() not in STATE_CHANGING_METHODS:
        return
    if not is_using_cookie_auth(request, settings):
        return

    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get(settings.csrf_header_name)
    if not verify_csrf_token(cookie_token, header_token):
        raise ForbiddenError(
            "Missing or invalid CSRF token.",
            error_code="csrf_verification_failed",
        )
