"""Safe Meta Ads Manager CSV parser, column mapper, and numeric/date validators."""

import csv
import hashlib
import io
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

# Canonical internal fields -> common Meta Ads Manager CSV header aliases (lowercase)
META_COLUMN_ALIASES: dict[str, list[str]] = {
    "reporting_date": [
        "reporting starts",
        "day",
        "date",
        "date start",
        "reporting_date",
        "start date",
    ],
    "reporting_period_end": [
        "reporting ends",
        "date stop",
        "end date",
        "reporting_period_end",
    ],
    "external_campaign_id": ["campaign id", "campaign_id"],
    "external_campaign_name": ["campaign name", "campaign", "campaign_name"],
    "external_ad_id": ["ad id", "ad_id"],
    "external_ad_name": ["ad name", "ad", "creative name", "ad_name"],
    "currency": ["currency", "account currency"],
    "spend": ["amount spent (usd)", "amount spent", "spend", "cost", "amount_spent"],
    "impressions": ["impressions", "impr"],
    "reach": ["reach"],
    "link_clicks": ["link clicks", "clicks (link)", "link_clicks", "outbound clicks"],
    "total_clicks": ["clicks (all)", "clicks", "total clicks", "total_clicks"],
    "video_views": [
        "3-second video plays",
        "video plays",
        "video views",
        "video_views",
        "thruplays",
    ],
    "conversions": [
        "purchases",
        "results",
        "conversions",
        "website purchases",
        "purchase conversions",
    ],
    "conversion_value": [
        "purchases conversion value",
        "conversion value",
        "purchase conversion value",
        "revenue",
        "conversion_value",
    ],
}

MAX_CSV_BYTES = 5 * 1024 * 1024  # 5 MB safety limit
MAX_CSV_ROWS = 10_000
VALID_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
CURRENCY_STRIP_RE = re.compile(r"[^\d.\-]")

REQUIRED_FIELDS = ("reporting_date", "spend", "impressions")


def compute_csv_sha256(content: str | bytes) -> str:
    data = content.encode("utf-8") if isinstance(content, str) else content
    return hashlib.sha256(data).hexdigest()


def parse_csv_rows(csv_content: str) -> tuple[list[str], list[dict[str, str]]]:
    """Decode CSV safely (handles UTF-8 BOM from Excel/Meta exports)."""
    cleaned = csv_content.lstrip("\ufeff")
    if len(cleaned.encode("utf-8")) > MAX_CSV_BYTES:
        raise ValueError("CSV file exceeds the 5 MB safety limit.")
    reader = csv.DictReader(io.StringIO(cleaned))
    if not reader.fieldnames:
        raise ValueError("CSV file is missing a header row.")
    headers = [h.strip() for h in reader.fieldnames if h and h.strip()]
    if not headers:
        raise ValueError("CSV file contains no usable column headers.")
    rows: list[dict[str, str]] = []
    for idx, raw in enumerate(reader):
        if idx >= MAX_CSV_ROWS:
            raise ValueError(f"CSV file exceeds maximum supported {MAX_CSV_ROWS} rows.")
        row = {
            (k.strip() if k else ""): (v.strip() if isinstance(v, str) else "")
            for k, v in raw.items()
            if k and k.strip()
        }
        if any(val != "" for val in row.values()):
            rows.append(row)
    return headers, rows


def suggest_meta_column_mapping(headers: list[str]) -> dict[str, str | None]:
    """Suggest best header match per canonical field based on Meta Ads Manager aliases."""
    lowered = {h.lower(): h for h in headers}
    mapping: dict[str, str | None] = {}
    for canonical, aliases in META_COLUMN_ALIASES.items():
        matched: str | None = None
        for alias in aliases:
            if alias in lowered:
                matched = lowered[alias]
                break
        if matched is None and canonical == "spend":
            # Support dynamic Meta exports like "Amount spent (EUR)" or "Amount spent (GBP)"
            for low, orig in lowered.items():
                if low.startswith("amount spent"):
                    matched = orig
                    break
        mapping[canonical] = matched
    return mapping


def parse_date_value(raw: str | None) -> date | None:
    if not raw or not raw.strip():
        return None
    text = raw.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date '{text}'. Expected YYYY-MM-DD.")


def parse_decimal_value(
    raw: str | None, *, field_name: str, required: bool = False
) -> Decimal | None:
    if raw is None or raw.strip() == "":
        if required:
            raise ValueError(f"Missing required decimal field '{field_name}'.")
        return None
    cleaned = raw.strip().replace(",", "")
    cleaned = CURRENCY_STRIP_RE.sub("", cleaned)
    if cleaned in {"", "-", "."}:
        if required:
            raise ValueError(f"Invalid number '{raw}' for '{field_name}'.")
        return None
    try:
        val = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid number '{raw}' for '{field_name}'.") from exc
    if val < 0:
        raise ValueError(f"'{field_name}' cannot be negative ({val}).")
    return val.quantize(Decimal("0.0001"))


def parse_int_value(raw: str | None, *, field_name: str, required: bool = False) -> int | None:
    dec = parse_decimal_value(raw, field_name=field_name, required=required)
    if dec is None:
        return None
    if dec != int(dec):
        raise ValueError(f"'{field_name}' must be a whole number (got '{raw}').")
    return int(dec)


def parse_currency_code(raw: str | None, *, fallback: str) -> str:
    candidate = (raw or fallback or "USD").strip().upper()
    if not VALID_CURRENCY_RE.match(candidate):
        raise ValueError(f"Invalid 3-letter ISO currency code '{candidate}'.")
    return candidate


def infer_currency_from_spend_header(header_name: str | None) -> str | None:
    if not header_name:
        return None
    match = re.search(r"\(([A-Z]{3})\)", header_name)
    return match.group(1) if match else None


def extract_row_ad_identifiers(
    rows: list[dict[str, str]], mapping: dict[str, str | None]
) -> list[str]:
    ad_id_col = mapping.get("external_ad_id")
    ad_name_col = mapping.get("external_ad_name")
    seen: list[str] = []
    seen_set: set[str] = set()
    for row in rows:
        ident = (
            (row.get(ad_id_col, "").strip() if ad_id_col else "")
            or (row.get(ad_name_col, "").strip() if ad_name_col else "")
        )
        if ident and ident not in seen_set:
            seen_set.add(ident)
            seen.append(ident)
    return seen[:200]


def compute_snapshot_dedupe_key(
    *,
    workspace_id: Any,
    variation_id: Any,
    reporting_date: date,
    reporting_period_end: date | None,
    external_ad_id: str | None,
    external_ad_name: str | None,
    import_source: str,
) -> str:
    raw = "|".join(
        [
            str(workspace_id),
            str(variation_id),
            reporting_date.isoformat(),
            reporting_period_end.isoformat() if reporting_period_end else "",
            (external_ad_id or "").strip().lower(),
            (external_ad_name or "").strip().lower(),
            import_source,
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
