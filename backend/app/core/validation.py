"""Shared domain validators for URLs, colors, currencies, slugs, and media signatures."""

import re
import secrets
from urllib.parse import urlparse
from uuid import UUID

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

ALLOWED_VIDEO_CONTENT_TYPES: dict[str, set[str]] = {
    "video/mp4": {".mp4"},
    "video/quicktime": {".mov"},
    "video/webm": {".webm"},
}

ALLOWED_IMAGE_CONTENT_TYPES: dict[str, set[str]] = {
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/webp": {".webp"},
}


def validate_http_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must be a valid http:// or https:// address.")
    if len(cleaned) > 2048:
        raise ValueError("URL must be at most 2048 characters long.")
    return cleaned


def validate_hex_color(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not HEX_COLOR_RE.match(cleaned):
        raise ValueError("Color must be a 6-digit hex code like #D94E28.")
    return cleaned.upper()


def validate_currency_code(value: str) -> str:
    cleaned = value.strip().upper()
    if not CURRENCY_RE.match(cleaned):
        raise ValueError("Currency must be a 3-letter ISO 4217 code (e.g., USD, EUR, GBP).")
    return cleaned


def normalize_sha256(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if not SHA256_RE.match(cleaned):
        raise ValueError("SHA-256 checksum must be a 64-character hexadecimal string.")
    return cleaned


def slugify_identifier(name: str, fallback: str = "item") -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return (base[:80] or fallback).strip("-")


def build_secure_storage_key(
    *,
    workspace_id: UUID,
    brand_id: UUID,
    media_type: str,
    extension: str,
) -> str:
    """Generate an unpredictable tenant-scoped S3 object key (never uses user filenames)."""
    safe_ext = extension.lower()
    if not safe_ext.startswith("."):
        safe_ext = f".{safe_ext}"
    random_token = secrets.token_hex(24)
    return f"workspaces/{workspace_id}/brands/{brand_id}/{media_type}/{random_token}{safe_ext}"


def verify_magic_bytes(content_type: str, header: bytes) -> bool:
    """Best-effort file signature check matching expected container/image magic bytes."""
    if not header:
        return False
    if content_type == "image/png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return header.startswith(b"\xff\xd8\xff")
    if content_type == "image/webp":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    if content_type in {"video/mp4", "video/quicktime"}:
        # ISO BMFF container carries 'ftyp' box marker at offset 4..8
        return len(header) >= 12 and header[4:8] in {b"ftyp", b"moov", b"mdat", b"wide"}
    if content_type == "video/webm":
        # EBML header for WebM/Matroska
        return header.startswith(b"\x1a\x45\xdf\xa3")
    return False
