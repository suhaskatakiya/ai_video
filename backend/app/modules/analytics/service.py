"""Analytics domain service: Meta CSV import, KPI aggregation, comparison, and insights."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.core.storage import ObjectStorageProvider
from app.db.base import utc_now
from app.modules.ai.models import AdVariation, CreativeBrief
from app.modules.analytics.csv_parser import (
    REQUIRED_FIELDS,
    compute_csv_sha256,
    compute_snapshot_dedupe_key,
    extract_row_ad_identifiers,
    infer_currency_from_spend_header,
    parse_csv_rows,
    parse_currency_code,
    parse_date_value,
    parse_decimal_value,
    parse_int_value,
    suggest_meta_column_mapping,
)
from app.modules.analytics.models import (
    AnalyticsImport,
    ImportSource,
    ImportStatus,
    VariationMetricSnapshot,
)
from app.modules.analytics.schemas import (
    AnalyticsImportResponse,
    AnalyticsOverviewResponse,
    CalculatedMetrics,
    CreativeComparisonResponse,
    CreativeInsight,
    CsvImportRequest,
    CsvPreviewRequest,
    CsvPreviewResponse,
    MappableVariationItem,
    MetricSnapshotRow,
    MetricTotals,
    PaginatedVariationMetricsResponse,
    ProductAnalyticsResponse,
    VariationDetailAnalyticsResponse,
    VariationMetricSummary,
)
from app.modules.brands.models import Brand
from app.modules.exports.models import ExportRecord
from app.modules.products.models import Product
from app.modules.users.models import User

MIN_IMPRESSIONS_FOR_COMPARISON = 1000


def _compute_calculated_metrics(
    *,
    spend: Decimal,
    impressions: int,
    link_clicks: int | None,
    total_clicks: int | None,
    conversions: int | None,
    conversion_value: Decimal | None,
) -> CalculatedMetrics:
    clicks = link_clicks if link_clicks is not None else total_clicks

    ctr: float | None = None
    if impressions > 0 and clicks is not None:
        ctr = round((clicks / impressions) * 100.0, 2)

    cpc: float | None = None
    if clicks is not None and clicks > 0:
        cpc = round(float(spend) / clicks, 4)

    cpm: float | None = None
    if impressions > 0:
        cpm = round((float(spend) / impressions) * 1000.0, 4)

    conv_rate: float | None = None
    if conversions is not None and clicks is not None and clicks > 0:
        conv_rate = round((conversions / clicks) * 100.0, 2)

    cpa: float | None = None
    if conversions is not None and conversions > 0:
        cpa = round(float(spend) / conversions, 4)

    roas: float | None = None
    if conversion_value is not None and spend > 0:
        roas = round(float(conversion_value / spend), 4)

    return CalculatedMetrics(
        ctr_percent=ctr,
        cpc=cpc,
        cpm=cpm,
        conversion_rate_percent=conv_rate,
        cpa=cpa,
        roas=roas,
    )


def _aggregate_snapshots(
    rows: list[VariationMetricSnapshot],
) -> tuple[MetricTotals, CalculatedMetrics, str | None, bool, date | None, date | None]:
    if not rows:
        return (
            MetricTotals(spend=0.0, impressions=0, snapshot_count=0),
            CalculatedMetrics(),
            None,
            False,
            None,
            None,
        )

    currencies = sorted({r.currency for r in rows})
    mixed = len(currencies) > 1
    currency = currencies[0] if len(currencies) == 1 else None

    spend = sum((Decimal(r.spend) for r in rows), Decimal("0"))
    impressions = sum(int(r.impressions) for r in rows)

    reach_vals = [r.reach for r in rows if r.reach is not None]
    link_vals = [r.link_clicks for r in rows if r.link_clicks is not None]
    total_vals = [r.total_clicks for r in rows if r.total_clicks is not None]
    video_vals = [r.video_views for r in rows if r.video_views is not None]
    conv_vals = [r.conversions for r in rows if r.conversions is not None]
    rev_vals = [Decimal(r.conversion_value) for r in rows if r.conversion_value is not None]

    reach = sum(reach_vals) if reach_vals else None
    link_clicks = sum(link_vals) if link_vals else None
    total_clicks = sum(total_vals) if total_vals else None
    video_views = sum(video_vals) if video_vals else None
    conversions = sum(conv_vals) if conv_vals else None
    conversion_value = sum(rev_vals, Decimal("0")) if rev_vals else None

    dates = [r.reporting_date for r in rows]
    end_dates = [r.reporting_period_end or r.reporting_date for r in rows]

    totals = MetricTotals(
        spend=round(float(spend), 2),
        impressions=impressions,
        reach=reach,
        link_clicks=link_clicks,
        total_clicks=total_clicks,
        video_views=video_views,
        conversions=conversions,
        conversion_value=round(float(conversion_value), 2)
        if conversion_value is not None
        else None,
        snapshot_count=len(rows),
    )

    # Suppress monetary rate ratios across mixed currencies so numbers are never misleading
    if mixed:
        calc = _compute_calculated_metrics(
            spend=Decimal("0"),
            impressions=impressions,
            link_clicks=link_clicks,
            total_clicks=total_clicks,
            conversions=conversions,
            conversion_value=None,
        )
        calc.cpc = None
        calc.cpm = None
        calc.cpa = None
        calc.roas = None
    else:
        calc = _compute_calculated_metrics(
            spend=spend,
            impressions=impressions,
            link_clicks=link_clicks,
            total_clicks=total_clicks,
            conversions=conversions,
            conversion_value=conversion_value,
        )

    return totals, calc, currency, mixed, min(dates), max(end_dates)


def _format_period(
    start: date | None, end: date | None, rows: list[VariationMetricSnapshot]
) -> str:
    if start and end:
        return f"{start.isoformat()} to {end.isoformat()}"
    if rows:
        mn = min(r.reporting_date for r in rows)
        mx = max(r.reporting_period_end or r.reporting_date for r in rows)
        return f"{mn.isoformat()} to {mx.isoformat()}"
    return "Selected period"


def _build_evidence_insights(
    summaries: list[VariationMetricSummary],
    *,
    reporting_period: str,
    mixed_currencies: bool,
) -> list[CreativeInsight]:
    """Generate deterministic, strictly factual observations (zero AI speculation)."""
    insights: list[CreativeInsight] = []
    if mixed_currencies:
        insights.append(
            CreativeInsight(
                kind="mixed_currencies",
                message=(
                    "Imported rows contain multiple currencies; CPC, CPM, CPA, and ROAS "
                    "comparisons are withheld to avoid mixing currencies."
                ),
                reporting_period=reporting_period,
            )
        )

    eligible = [s for s in summaries if s.totals.impressions >= MIN_IMPRESSIONS_FOR_COMPARISON]
    for s in summaries:
        if s.totals.impressions < MIN_IMPRESSIONS_FOR_COMPARISON:
            insights.append(
                CreativeInsight(
                    kind="insufficient_impressions",
                    message=(
                        f"Variation {s.variation_index} has {s.totals.impressions:,} impressions "
                        f"({reporting_period}), below the {MIN_IMPRESSIONS_FOR_COMPARISON:,} "
                        "minimum threshold for a meaningful comparison."
                    ),
                    reporting_period=reporting_period,
                    variation_id=s.variation_id,
                )
            )

    if len(eligible) >= 2:
        with_ctr = [s for s in eligible if s.calculated.ctr_percent is not None]
        if len(with_ctr) >= 2:
            ranked = sorted(with_ctr, key=lambda x: x.calculated.ctr_percent or 0.0, reverse=True)
            top, runner = ranked[0], ranked[1]
            if (top.calculated.ctr_percent or 0.0) > (runner.calculated.ctr_percent or 0.0):
                insights.append(
                    CreativeInsight(
                        kind="higher_ctr",
                        message=(
                            f"Variation {top.variation_index} recorded a higher CTR "
                            f"({top.calculated.ctr_percent:.2f}%) than Variation "
                            f"{runner.variation_index} ({runner.calculated.ctr_percent:.2f}%) "
                            f"over {reporting_period} (no statistical significance test applied)."
                        ),
                        reporting_period=reporting_period,
                        variation_id=top.variation_id,
                    )
                )

        if not mixed_currencies:
            with_cpc = [s for s in eligible if s.calculated.cpc is not None]
            if len(with_cpc) >= 2:
                ranked = sorted(with_cpc, key=lambda x: x.calculated.cpc or 0.0)
                low, nxt = ranked[0], ranked[1]
                if (low.calculated.cpc or 0.0) < (nxt.calculated.cpc or 0.0):
                    insights.append(
                        CreativeInsight(
                            kind="lower_cpc",
                            message=(
                                f"Variation {low.variation_index} had a lower CPC "
                                f"({low.currency or ''} {low.calculated.cpc:.2f}) than Variation "
                                f"{nxt.variation_index} ({nxt.currency or ''} "
                                f"{nxt.calculated.cpc:.2f}) over {reporting_period}."
                            ),
                            reporting_period=reporting_period,
                            variation_id=low.variation_id,
                        )
                    )

            with_cpa = [s for s in eligible if s.calculated.cpa is not None]
            if len(with_cpa) >= 2:
                ranked = sorted(with_cpa, key=lambda x: x.calculated.cpa or 0.0)
                low, nxt = ranked[0], ranked[1]
                if (low.calculated.cpa or 0.0) < (nxt.calculated.cpa or 0.0):
                    insights.append(
                        CreativeInsight(
                            kind="lower_cpa",
                            message=(
                                f"Variation {low.variation_index} had a lower CPA "
                                f"({low.currency or ''} {low.calculated.cpa:.2f}) than Variation "
                                f"{nxt.variation_index} ({nxt.currency or ''} "
                                f"{nxt.calculated.cpa:.2f}) over {reporting_period}."
                            ),
                            reporting_period=reporting_period,
                            variation_id=low.variation_id,
                        )
                    )

            with_roas = [s for s in eligible if s.calculated.roas is not None]
            if len(with_roas) >= 2:
                ranked = sorted(with_roas, key=lambda x: x.calculated.roas or 0.0, reverse=True)
                top, runner = ranked[0], ranked[1]
                if (top.calculated.roas or 0.0) > (runner.calculated.roas or 0.0):
                    insights.append(
                        CreativeInsight(
                            kind="higher_roas",
                            message=(
                                f"Variation {top.variation_index} recorded a higher ROAS "
                                f"({top.calculated.roas:.2f}x) than Variation "
                                f"{runner.variation_index} ({runner.calculated.roas:.2f}x) "
                                f"over {reporting_period}."
                            ),
                            reporting_period=reporting_period,
                            variation_id=top.variation_id,
                        )
                    )

    if summaries and all(s.totals.conversions is None for s in summaries):
        insights.append(
            CreativeInsight(
                kind="missing_conversions",
                message=(
                    f"No conversion data was included in the imported report for "
                    f"{reporting_period}; CPA and conversion rate cannot be computed."
                ),
                reporting_period=reporting_period,
            )
        )

    return insights


class AnalyticsService:
    """Manages Meta CSV imports, metric snapshots, summaries, and comparisons."""

    @staticmethod
    def preview_csv(payload: CsvPreviewRequest) -> CsvPreviewResponse:
        try:
            headers, rows = parse_csv_rows(payload.csv_content)
        except ValueError as exc:
            raise AppException(str(exc), status_code=400, error_code="invalid_csv") from exc

        suggested = suggest_meta_column_mapping(headers)
        ad_idents = extract_row_ad_identifiers(rows, suggested)
        return CsvPreviewResponse(
            filename=payload.filename,
            headers=headers,
            suggested_mapping=suggested,
            sample_rows=rows[:10],
            total_rows=len(rows),
            distinct_ad_identifiers=ad_idents,
            file_sha256=compute_csv_sha256(payload.csv_content),
        )

    @staticmethod
    def list_mappable_variations(
        db: Session, *, workspace_id: UUID
    ) -> list[MappableVariationItem]:
        rows = db.execute(
            select(AdVariation, CreativeBrief, Brand, Product)
            .join(CreativeBrief, AdVariation.brief_id == CreativeBrief.id)
            .join(Brand, CreativeBrief.brand_id == Brand.id)
            .join(Product, CreativeBrief.product_id == Product.id)
            .where(AdVariation.workspace_id == workspace_id)
            .order_by(CreativeBrief.created_at.desc(), AdVariation.variation_index.asc())
        ).all()
        exports = db.execute(
            select(ExportRecord).where(ExportRecord.workspace_id == workspace_id)
        ).scalars().all()
        exports_by_var: dict[UUID, list[dict[str, Any]]] = defaultdict(list)
        for ex in exports:
            exports_by_var[ex.variation_id].append(
                {
                    "export_id": str(ex.id),
                    "aspect_ratio": ex.aspect_ratio,
                    "created_at": ex.created_at.isoformat(),
                }
            )
        return [
            MappableVariationItem(
                variation_id=var.id,
                variation_index=var.variation_index,
                opening_hook=var.opening_hook,
                brand_id=brand.id,
                brand_name=brand.name,
                product_id=product.id,
                product_name=product.name,
                creative_brief_id=brief.id,
                brief_title=brief.title,
                exports=exports_by_var.get(var.id, []),
            )
            for var, brief, brand, product in rows
        ]

    @staticmethod
    def _resolve_variation_context(
        db: Session,
        *,
        workspace_id: UUID,
        variation_id: UUID,
        export_record_id: UUID | None,
    ) -> tuple[AdVariation, CreativeBrief, Brand, Product, ExportRecord | None]:
        row = db.execute(
            select(AdVariation, CreativeBrief, Brand, Product)
            .join(CreativeBrief, AdVariation.brief_id == CreativeBrief.id)
            .join(Brand, CreativeBrief.brand_id == Brand.id)
            .join(Product, CreativeBrief.product_id == Product.id)
            .where(AdVariation.id == variation_id, AdVariation.workspace_id == workspace_id)
        ).first()
        if row is None:
            raise NotFoundError(f"Variation '{variation_id}' not found in workspace.")
        variation, brief, brand, product = row

        export_obj: ExportRecord | None = None
        if export_record_id is not None:
            export_obj = db.execute(
                select(ExportRecord).where(
                    ExportRecord.id == export_record_id,
                    ExportRecord.workspace_id == workspace_id,
                    ExportRecord.variation_id == variation.id,
                )
            ).scalar_one_or_none()
            if export_obj is None:
                raise AppException(
                    "Selected export record does not match the mapped variation in this workspace.",
                    status_code=400,
                    error_code="invalid_export_mapping",
                )
        return variation, brief, brand, product, export_obj

    @staticmethod
    def import_meta_csv(
        db: Session,
        *,
        workspace_id: UUID,
        user: User,
        payload: CsvImportRequest,
    ) -> AnalyticsImportResponse:
        try:
            _, rows = parse_csv_rows(payload.csv_content)
        except ValueError as exc:
            raise AppException(str(exc), status_code=400, error_code="invalid_csv") from exc

        for req_field in REQUIRED_FIELDS:
            if not payload.column_mapping.get(req_field):
                raise AppException(
                    f"Required CSV column mapping missing for '{req_field}'.",
                    status_code=400,
                    error_code="missing_column_mapping",
                )

        file_sha = compute_csv_sha256(payload.csv_content)
        if not payload.allow_reimport:
            dup = db.execute(
                select(AnalyticsImport).where(
                    AnalyticsImport.workspace_id == workspace_id,
                    AnalyticsImport.file_sha256 == file_sha,
                    AnalyticsImport.status != ImportStatus.FAILED.value,
                )
            ).scalar_one_or_none()
            if dup is not None:
                raise ConflictError(
                    "This exact CSV file has already been imported. Upload a corrected file "
                    "or enable re-import to update existing snapshots."
                )

        try:
            default_curr = parse_currency_code(payload.default_currency, fallback="USD")
        except ValueError as exc:
            raise AppException(str(exc), status_code=400, error_code="invalid_currency") from exc

        header_currency = infer_currency_from_spend_header(payload.column_mapping.get("spend"))
        effective_default_currency = header_currency or default_curr

        # Cache resolved variation contexts for speed and strict workspace ownership checks
        var_cache: dict[
            tuple[UUID, UUID | None],
            tuple[AdVariation, CreativeBrief, Brand, Product, ExportRecord | None],
        ] = {}

        def _get_var_ctx(
            var_id: UUID, exp_id: UUID | None
        ) -> tuple[AdVariation, CreativeBrief, Brand, Product, ExportRecord | None]:
            key = (var_id, exp_id)
            if key not in var_cache:
                var_cache[key] = AnalyticsService._resolve_variation_context(
                    db,
                    workspace_id=workspace_id,
                    variation_id=var_id,
                    export_record_id=exp_id,
                )
            return var_cache[key]

        batch = AnalyticsImport(
            workspace_id=workspace_id,
            uploaded_by_user_id=user.id,
            source=ImportSource.META_CSV.value,
            original_filename=payload.filename[:255],
            file_sha256=file_sha,
            currency=effective_default_currency,
            status=ImportStatus.COMPLETED.value,
            total_rows=len(rows),
            imported_rows=0,
            updated_rows=0,
            skipped_rows=0,
            error_rows=0,
            column_mapping=payload.column_mapping,
            row_errors=[],
        )
        db.add(batch)
        db.flush()

        def _col(row: dict[str, str], field: str) -> str | None:
            col_name = payload.column_mapping.get(field)
            if not col_name:
                return None
            return row.get(col_name)

        imported = 0
        updated = 0
        skipped = 0
        row_errors: list[dict[str, Any]] = []

        for idx, row in enumerate(rows, start=2):  # 1-indexed header -> first data row = 2
            try:
                ext_campaign_id = (_col(row, "external_campaign_id") or "").strip() or None
                ext_campaign_name = (_col(row, "external_campaign_name") or "").strip() or None
                ext_ad_id = (_col(row, "external_ad_id") or "").strip() or None
                ext_ad_name = (_col(row, "external_ad_name") or "").strip() or None

                # Explicit variation mapping — NEVER guess by fuzzy text matching!
                mapping = None
                if ext_ad_id and ext_ad_id in payload.ad_identifier_map:
                    mapping = payload.ad_identifier_map[ext_ad_id]
                elif ext_ad_name and ext_ad_name in payload.ad_identifier_map:
                    mapping = payload.ad_identifier_map[ext_ad_name]

                if mapping is not None:
                    var_id, exp_id = mapping.variation_id, mapping.export_record_id
                elif payload.default_variation_id is not None:
                    var_id = payload.default_variation_id
                    exp_id = payload.default_export_record_id
                else:
                    raise ValueError(
                        "Row has no explicit FrameTest variation mapping. "
                        "Map the ad identifier or select a target variation before importing."
                    )

                variation, brief, brand, product, export_obj = _get_var_ctx(var_id, exp_id)

                rep_date = parse_date_value(_col(row, "reporting_date"))
                if rep_date is None:
                    raise ValueError("Missing required 'reporting_date'.")
                rep_end = parse_date_value(_col(row, "reporting_period_end"))
                if rep_end is not None and rep_end < rep_date:
                    raise ValueError("reporting_period_end cannot precede reporting_date.")

                currency = parse_currency_code(
                    _col(row, "currency"), fallback=effective_default_currency
                )
                spend = parse_decimal_value(_col(row, "spend"), field_name="spend", required=True)
                impressions = parse_int_value(
                    _col(row, "impressions"), field_name="impressions", required=True
                )
                assert spend is not None and impressions is not None

                reach = parse_int_value(_col(row, "reach"), field_name="reach")
                link_clicks = parse_int_value(_col(row, "link_clicks"), field_name="link_clicks")
                total_clicks = parse_int_value(_col(row, "total_clicks"), field_name="total_clicks")
                video_views = parse_int_value(_col(row, "video_views"), field_name="video_views")
                conversions = parse_int_value(_col(row, "conversions"), field_name="conversions")
                conv_value = parse_decimal_value(
                    _col(row, "conversion_value"), field_name="conversion_value"
                )

                dedupe_key = compute_snapshot_dedupe_key(
                    workspace_id=workspace_id,
                    variation_id=variation.id,
                    reporting_date=rep_date,
                    reporting_period_end=rep_end,
                    external_ad_id=ext_ad_id,
                    external_ad_name=ext_ad_name,
                    import_source=ImportSource.META_CSV.value,
                )
                existing_snap = db.execute(
                    select(VariationMetricSnapshot).where(
                        VariationMetricSnapshot.workspace_id == workspace_id,
                        VariationMetricSnapshot.dedupe_key == dedupe_key,
                    )
                ).scalar_one_or_none()

                now = utc_now()
                if existing_snap is not None:
                    existing_snap.import_id = batch.id
                    existing_snap.export_record_id = (
                        export_obj.id if export_obj else existing_snap.export_record_id
                    )
                    existing_snap.external_campaign_id = ext_campaign_id
                    existing_snap.external_campaign_name = ext_campaign_name
                    existing_snap.currency = currency
                    existing_snap.spend = spend
                    existing_snap.impressions = impressions
                    existing_snap.reach = reach
                    existing_snap.link_clicks = link_clicks
                    existing_snap.total_clicks = total_clicks
                    existing_snap.video_views = video_views
                    existing_snap.conversions = conversions
                    existing_snap.conversion_value = conv_value
                    existing_snap.imported_at = now
                    db.add(existing_snap)
                    updated += 1
                else:
                    snap = VariationMetricSnapshot(
                        workspace_id=workspace_id,
                        import_id=batch.id,
                        brand_id=brand.id,
                        product_id=product.id,
                        creative_brief_id=brief.id,
                        variation_id=variation.id,
                        export_record_id=export_obj.id if export_obj else None,
                        external_campaign_id=ext_campaign_id,
                        external_campaign_name=ext_campaign_name,
                        external_ad_id=ext_ad_id,
                        external_ad_name=ext_ad_name,
                        reporting_date=rep_date,
                        reporting_period_end=rep_end,
                        currency=currency,
                        spend=spend,
                        impressions=impressions,
                        reach=reach,
                        link_clicks=link_clicks,
                        total_clicks=total_clicks,
                        video_views=video_views,
                        conversions=conversions,
                        conversion_value=conv_value,
                        dedupe_key=dedupe_key,
                        import_source=ImportSource.META_CSV.value,
                        imported_at=now,
                    )
                    db.add(snap)
                    imported += 1
            except (ValueError, NotFoundError, AppException) as exc:
                row_errors.append(
                    {
                        "row_number": idx,
                        "message": str(exc.message if isinstance(exc, AppException) else exc),
                    }
                )

        batch.imported_rows = imported
        batch.updated_rows = updated
        batch.skipped_rows = skipped
        batch.error_rows = len(row_errors)
        batch.row_errors = row_errors[:200]
        if imported == 0 and updated == 0 and row_errors:
            batch.status = ImportStatus.FAILED.value
        elif row_errors:
            batch.status = ImportStatus.COMPLETED_WITH_ERRORS.value
        else:
            batch.status = ImportStatus.COMPLETED.value

        db.add(batch)
        db.commit()
        db.refresh(batch)
        return AnalyticsImportResponse.model_validate(batch)

    @staticmethod
    def _load_snapshots(
        db: Session,
        *,
        workspace_id: UUID,
        start_date: date | None = None,
        end_date: date | None = None,
        brand_id: UUID | None = None,
        product_id: UUID | None = None,
        creative_brief_id: UUID | None = None,
        variation_id: UUID | None = None,
    ) -> list[VariationMetricSnapshot]:
        stmt = select(VariationMetricSnapshot).where(
            VariationMetricSnapshot.workspace_id == workspace_id
        )
        if start_date is not None:
            stmt = stmt.where(VariationMetricSnapshot.reporting_date >= start_date)
        if end_date is not None:
            stmt = stmt.where(VariationMetricSnapshot.reporting_date <= end_date)
        if brand_id is not None:
            stmt = stmt.where(VariationMetricSnapshot.brand_id == brand_id)
        if product_id is not None:
            stmt = stmt.where(VariationMetricSnapshot.product_id == product_id)
        if creative_brief_id is not None:
            stmt = stmt.where(VariationMetricSnapshot.creative_brief_id == creative_brief_id)
        if variation_id is not None:
            stmt = stmt.where(VariationMetricSnapshot.variation_id == variation_id)
        stmt = stmt.order_by(VariationMetricSnapshot.reporting_date.desc())
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def _build_variation_summaries(
        db: Session,
        *,
        workspace_id: UUID,
        snapshots: list[VariationMetricSnapshot],
        storage: ObjectStorageProvider,
        settings: Settings,
    ) -> list[VariationMetricSummary]:
        if not snapshots:
            return []
        grouped: dict[UUID, list[VariationMetricSnapshot]] = defaultdict(list)
        for snap in snapshots:
            grouped[snap.variation_id].append(snap)

        var_ids = list(grouped.keys())
        meta_rows = db.execute(
            select(AdVariation, CreativeBrief, Brand, Product)
            .join(CreativeBrief, AdVariation.brief_id == CreativeBrief.id)
            .join(Brand, CreativeBrief.brand_id == Brand.id)
            .join(Product, CreativeBrief.product_id == Product.id)
            .where(AdVariation.workspace_id == workspace_id, AdVariation.id.in_(var_ids))
        ).all()
        meta_map = {v.id: (v, b, br, p) for v, b, br, p in meta_rows}

        summaries: list[VariationMetricSummary] = []
        for var_id, group_rows in grouped.items():
            if var_id not in meta_map:
                continue
            variation, brief, brand, product = meta_map[var_id]
            totals, calc, currency, mixed, first_dt, last_dt = _aggregate_snapshots(group_rows)
            export_id = next(
                (r.export_record_id for r in group_rows if r.export_record_id is not None), None
            )
            preview_url: str | None = None
            if export_id is not None and storage.is_configured():
                ex = db.get(ExportRecord, export_id)
                if ex and ex.output_media:
                    try:
                        preview_url = storage.create_presigned_download_url(
                            object_key=ex.output_media.storage_key,
                            expires_in_seconds=settings.s3_presigned_download_expires_seconds,
                        )
                    except Exception:
                        preview_url = None

            summaries.append(
                VariationMetricSummary(
                    variation_id=variation.id,
                    variation_index=variation.variation_index,
                    opening_hook=variation.opening_hook,
                    creative_angle=variation.creative_angle,
                    cta=variation.cta,
                    brand_id=brand.id,
                    brand_name=brand.name,
                    product_id=product.id,
                    product_name=product.name,
                    creative_brief_id=brief.id,
                    brief_title=brief.title,
                    export_record_id=export_id,
                    export_preview_url=preview_url,
                    currency=currency,
                    mixed_currencies=mixed,
                    totals=totals,
                    calculated=calc,
                    first_reporting_date=first_dt,
                    last_reporting_date=last_dt,
                )
            )
        summaries.sort(key=lambda s: (s.creative_brief_id, s.variation_index))
        return summaries

    @staticmethod
    def get_overview(
        db: Session,
        *,
        workspace_id: UUID,
        start_date: date | None = None,
        end_date: date | None = None,
        brand_id: UUID | None = None,
        product_id: UUID | None = None,
    ) -> AnalyticsOverviewResponse:
        snaps = AnalyticsService._load_snapshots(
            db,
            workspace_id=workspace_id,
            start_date=start_date,
            end_date=end_date,
            brand_id=brand_id,
            product_id=product_id,
        )
        totals, calc, currency, mixed, _, _ = _aggregate_snapshots(snaps)
        imports_count = int(
            db.execute(
                select(func.count(AnalyticsImport.id)).where(
                    AnalyticsImport.workspace_id == workspace_id
                )
            ).scalar_one()
            or 0
        )
        return AnalyticsOverviewResponse(
            start_date=start_date,
            end_date=end_date,
            currency=currency,
            mixed_currencies=mixed,
            totals=totals,
            calculated=calc,
            has_data=len(snaps) > 0,
            imports_count=imports_count,
            variations_tracked=len({s.variation_id for s in snaps}),
        )

    @staticmethod
    def list_variation_metrics(
        db: Session,
        *,
        workspace_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
        start_date: date | None = None,
        end_date: date | None = None,
        brand_id: UUID | None = None,
        product_id: UUID | None = None,
        creative_brief_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedVariationMetricsResponse:
        snaps = AnalyticsService._load_snapshots(
            db,
            workspace_id=workspace_id,
            start_date=start_date,
            end_date=end_date,
            brand_id=brand_id,
            product_id=product_id,
            creative_brief_id=creative_brief_id,
        )
        summaries = AnalyticsService._build_variation_summaries(
            db,
            workspace_id=workspace_id,
            snapshots=snaps,
            storage=storage,
            settings=settings,
        )
        total = len(summaries)
        start = (page - 1) * page_size
        return PaginatedVariationMetricsResponse(
            items=summaries[start : start + page_size],
            total=total,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    def get_variation_detail(
        db: Session,
        *,
        workspace_id: UUID,
        variation_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> VariationDetailAnalyticsResponse:
        row = db.execute(
            select(AdVariation, CreativeBrief, Brand, Product)
            .join(CreativeBrief, AdVariation.brief_id == CreativeBrief.id)
            .join(Brand, CreativeBrief.brand_id == Brand.id)
            .join(Product, CreativeBrief.product_id == Product.id)
            .where(AdVariation.id == variation_id, AdVariation.workspace_id == workspace_id)
        ).first()
        if row is None:
            raise NotFoundError("Variation not found.")
        variation, brief, brand, product = row

        snaps = AnalyticsService._load_snapshots(
            db,
            workspace_id=workspace_id,
            variation_id=variation_id,
            start_date=start_date,
            end_date=end_date,
        )
        if snaps:
            summary = AnalyticsService._build_variation_summaries(
                db, workspace_id=workspace_id, snapshots=snaps, storage=storage, settings=settings
            )[0]
        else:
            summary = VariationMetricSummary(
                variation_id=variation.id,
                variation_index=variation.variation_index,
                opening_hook=variation.opening_hook,
                creative_angle=variation.creative_angle,
                cta=variation.cta,
                brand_id=brand.id,
                brand_name=brand.name,
                product_id=product.id,
                product_name=product.name,
                creative_brief_id=brief.id,
                brief_title=brief.title,
                currency=None,
                totals=MetricTotals(spend=0.0, impressions=0, snapshot_count=0),
                calculated=CalculatedMetrics(),
            )

        snap_rows = [
            MetricSnapshotRow(
                id=s.id,
                reporting_date=s.reporting_date,
                reporting_period_end=s.reporting_period_end,
                external_campaign_id=s.external_campaign_id,
                external_campaign_name=s.external_campaign_name,
                external_ad_id=s.external_ad_id,
                external_ad_name=s.external_ad_name,
                currency=s.currency,
                spend=round(float(s.spend), 4),
                impressions=s.impressions,
                reach=s.reach,
                link_clicks=s.link_clicks,
                total_clicks=s.total_clicks,
                video_views=s.video_views,
                conversions=s.conversions,
                conversion_value=round(float(s.conversion_value), 4)
                if s.conversion_value is not None
                else None,
                calculated=_compute_calculated_metrics(
                    spend=Decimal(s.spend),
                    impressions=s.impressions,
                    link_clicks=s.link_clicks,
                    total_clicks=s.total_clicks,
                    conversions=s.conversions,
                    conversion_value=Decimal(s.conversion_value)
                    if s.conversion_value is not None
                    else None,
                ),
                import_source=s.import_source,
                imported_at=s.imported_at,
            )
            for s in snaps
        ]
        return VariationDetailAnalyticsResponse(summary=summary, snapshots=snap_rows)

    @staticmethod
    def get_product_analytics(
        db: Session,
        *,
        workspace_id: UUID,
        product_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ProductAnalyticsResponse:
        row = db.execute(
            select(Product, Brand)
            .join(Brand, Product.brand_id == Brand.id)
            .where(Product.id == product_id, Product.workspace_id == workspace_id)
        ).first()
        if row is None:
            raise NotFoundError("Product not found.")
        product, brand = row

        snaps = AnalyticsService._load_snapshots(
            db,
            workspace_id=workspace_id,
            product_id=product_id,
            start_date=start_date,
            end_date=end_date,
        )
        totals, calc, currency, mixed, _, _ = _aggregate_snapshots(snaps)
        summaries = AnalyticsService._build_variation_summaries(
            db, workspace_id=workspace_id, snapshots=snaps, storage=storage, settings=settings
        )
        return ProductAnalyticsResponse(
            product_id=product.id,
            product_name=product.name,
            brand_id=brand.id,
            brand_name=brand.name,
            currency=currency,
            mixed_currencies=mixed,
            totals=totals,
            calculated=calc,
            variations=summaries,
        )

    @staticmethod
    def get_creative_comparison(
        db: Session,
        *,
        workspace_id: UUID,
        storage: ObjectStorageProvider,
        settings: Settings,
        product_id: UUID | None = None,
        creative_brief_id: UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> CreativeComparisonResponse:
        snaps = AnalyticsService._load_snapshots(
            db,
            workspace_id=workspace_id,
            product_id=product_id,
            creative_brief_id=creative_brief_id,
            start_date=start_date,
            end_date=end_date,
        )
        _, _, currency, mixed, first_dt, last_dt = _aggregate_snapshots(snaps)
        summaries = AnalyticsService._build_variation_summaries(
            db, workspace_id=workspace_id, snapshots=snaps, storage=storage, settings=settings
        )
        period = _format_period(start_date or first_dt, end_date or last_dt, snaps)
        insights = _build_evidence_insights(
            summaries, reporting_period=period, mixed_currencies=mixed
        )
        return CreativeComparisonResponse(
            product_id=product_id,
            creative_brief_id=creative_brief_id,
            start_date=start_date,
            end_date=end_date,
            currency=currency,
            mixed_currencies=mixed,
            min_impressions_for_comparison=MIN_IMPRESSIONS_FOR_COMPARISON,
            variations=summaries,
            insights=insights,
        )

    @staticmethod
    def list_imports(db: Session, *, workspace_id: UUID) -> list[AnalyticsImportResponse]:
        rows = db.execute(
            select(AnalyticsImport)
            .where(AnalyticsImport.workspace_id == workspace_id)
            .order_by(AnalyticsImport.created_at.desc())
        ).scalars().all()
        return [AnalyticsImportResponse.model_validate(r) for r in rows]

    @staticmethod
    def get_import(
        db: Session, *, workspace_id: UUID, import_id: UUID
    ) -> AnalyticsImportResponse:
        row = db.execute(
            select(AnalyticsImport).where(
                AnalyticsImport.id == import_id,
                AnalyticsImport.workspace_id == workspace_id,
            )
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("Analytics import batch not found.")
        return AnalyticsImportResponse.model_validate(row)
