"""Pydantic schemas for Meta Ads Manager CSV imports, metrics, and creative comparison."""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CalculatedMetrics(BaseModel):
    """Derived KPIs computed safely from raw sums (None = missing or zero denominator)."""

    ctr_percent: float | None = None
    cpc: float | None = None
    cpm: float | None = None
    conversion_rate_percent: float | None = None
    cpa: float | None = None
    roas: float | None = None


class MetricTotals(BaseModel):
    spend: float
    impressions: int
    reach: int | None = None
    link_clicks: int | None = None
    total_clicks: int | None = None
    video_views: int | None = None
    conversions: int | None = None
    conversion_value: float | None = None
    snapshot_count: int = 0


class AnalyticsOverviewResponse(BaseModel):
    start_date: date | None
    end_date: date | None
    currency: str | None
    mixed_currencies: bool
    totals: MetricTotals
    calculated: CalculatedMetrics
    has_data: bool
    imports_count: int
    variations_tracked: int


class VariationMetricSummary(BaseModel):
    variation_id: UUID
    variation_index: int
    opening_hook: str
    creative_angle: str | None = None
    cta: str
    brand_id: UUID
    brand_name: str
    product_id: UUID
    product_name: str
    creative_brief_id: UUID
    brief_title: str
    export_record_id: UUID | None = None
    export_preview_url: str | None = None
    currency: str | None
    mixed_currencies: bool = False
    totals: MetricTotals
    calculated: CalculatedMetrics
    first_reporting_date: date | None = None
    last_reporting_date: date | None = None


class PaginatedVariationMetricsResponse(BaseModel):
    items: list[VariationMetricSummary]
    total: int
    page: int
    page_size: int


class MetricSnapshotRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reporting_date: date
    reporting_period_end: date | None
    external_campaign_id: str | None
    external_campaign_name: str | None
    external_ad_id: str | None
    external_ad_name: str | None
    currency: str
    spend: float
    impressions: int
    reach: int | None
    link_clicks: int | None
    total_clicks: int | None
    video_views: int | None
    conversions: int | None
    conversion_value: float | None
    calculated: CalculatedMetrics
    import_source: str
    imported_at: datetime


class VariationDetailAnalyticsResponse(BaseModel):
    summary: VariationMetricSummary
    snapshots: list[MetricSnapshotRow]


class ProductAnalyticsResponse(BaseModel):
    product_id: UUID
    product_name: str
    brand_id: UUID
    brand_name: str
    currency: str | None
    mixed_currencies: bool
    totals: MetricTotals
    calculated: CalculatedMetrics
    variations: list[VariationMetricSummary]


class CreativeInsight(BaseModel):
    kind: Literal[
        "higher_ctr",
        "lower_cpc",
        "lower_cpa",
        "higher_roas",
        "insufficient_impressions",
        "missing_conversions",
        "mixed_currencies",
    ]
    message: str
    reporting_period: str
    variation_id: UUID | None = None


class CreativeComparisonResponse(BaseModel):
    product_id: UUID | None
    creative_brief_id: UUID | None
    start_date: date | None
    end_date: date | None
    currency: str | None
    mixed_currencies: bool
    min_impressions_for_comparison: int
    variations: list[VariationMetricSummary]
    insights: list[CreativeInsight]


class MappableVariationItem(BaseModel):
    variation_id: UUID
    variation_index: int
    opening_hook: str
    brand_id: UUID
    brand_name: str
    product_id: UUID
    product_name: str
    creative_brief_id: UUID
    brief_title: str
    exports: list[dict[str, Any]] = Field(default_factory=list)


class CsvPreviewRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    csv_content: str = Field(min_length=1)


class CsvPreviewResponse(BaseModel):
    filename: str
    headers: list[str]
    suggested_mapping: dict[str, str | None]
    sample_rows: list[dict[str, str]]
    total_rows: int
    distinct_ad_identifiers: list[str]
    file_sha256: str


class RowVariationMapping(BaseModel):
    """Explicit user mapping from an ad name/ID (or exact row index) to a FrameTest variation."""

    variation_id: UUID
    export_record_id: UUID | None = None


class CsvImportRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    csv_content: str = Field(min_length=1)
    default_currency: str = Field(default="USD", min_length=3, max_length=10)
    column_mapping: dict[str, str | None]
    # Maps external ad_id or ad_name -> variation/export
    ad_identifier_map: dict[str, RowVariationMapping] = Field(default_factory=dict)
    # Optional fallback explicit mapping applied ONLY when user explicitly selects one variation
    default_variation_id: UUID | None = None
    default_export_record_id: UUID | None = None
    # Allow re-importing a previously uploaded identical file SHA (updates rows via dedupe_key)
    allow_reimport: bool = False


class ImportRowError(BaseModel):
    row_number: int
    field: str | None = None
    message: str


class AnalyticsImportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    source: str
    original_filename: str
    file_sha256: str
    currency: str
    status: str
    total_rows: int
    imported_rows: int
    updated_rows: int
    skipped_rows: int
    error_rows: int
    column_mapping: dict[str, Any]
    row_errors: list[dict[str, Any]]
    created_at: datetime
