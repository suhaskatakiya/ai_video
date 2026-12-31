# FrameTest AI — Analytics & Meta Ads Manager CSV Import (Phase 7)

## 1. Objective

Help e-commerce and homeware brands compare opening hook variations generated from the **same product demonstration** using real imported advertising performance data — never fabricated sample metrics.

## 2. Database Models (`20261231_0006`)

- **`analytics_imports`**: Tracks each import batch (`original_filename`, `file_sha256`, `currency`, `status`, row counts, `column_mapping`, and `row_errors`).
- **`variation_metric_snapshots`**: Stores exact **raw imported values** (`Numeric(14, 4)` for `spend` and `conversion_value`; nullable integers for optional fields) linked explicitly to `workspace_id`, `brand_id`, `product_id`, `creative_brief_id`, `variation_id`, and optional `export_record_id`.

## 3. Supported Meta Ads Manager Column Aliases

The parser (`backend/app/modules/analytics/csv_parser.py`) handles UTF-8 BOM exports, currency symbols, thousands commas, and common Meta headers including:
- `Reporting starts` / `Day` / `Date`
- `Reporting ends` / `Date stop`
- `Campaign ID` / `Campaign name`, `Ad ID` / `Ad name`
- `Amount spent (USD)` / `Amount spent (EUR)` / `Spend` (auto-infers currency from header)
- `Impressions`, `Reach`, `Link clicks`, `Clicks (all)`, `3-second video plays` / `ThruPlays`
- `Purchases` / `Results`, `Purchases conversion value` / `Revenue`

Max file size: `5 MB`, max rows: `10,000`. Negative numbers, invalid currencies, reversed date ranges, and non-integer counts are rejected with row-level errors.

## 4. Explicit Mapping & Deduplication

- Rows are **never** fuzzy-matched or guessed onto creative variations. Users explicitly map each Ad ID/Name (or explicitly select a single target variation).
- Duplicate identical files (`file_sha256`) are rejected unless `allow_reimport: true` is passed.
- Each snapshot gets a deterministic `dedupe_key` (`SHA-256` of workspace, variation, reporting dates, external ad ID/name, and import source). Re-importing corrected CSVs **updates** matching rows rather than duplicating metrics.

## 5. Calculated Metrics (Zero-Denominator Safe)

Computed strictly at read time from raw sums (`None` → displayed as `—` in UI):
- **CTR (%)** = `(clicks / impressions) × 100`
- **CPC** = `spend / clicks`
- **CPM** = `(spend / impressions) × 1000`
- **Conversion Rate (%)** = `(conversions / clicks) × 100`
- **CPA** = `spend / conversions`
- **ROAS** = `conversion_value / spend`

When filtered snapshots contain multiple currencies, `mixed_currencies: true` is returned and monetary ratio metrics (`CPC`, `CPM`, `CPA`, `ROAS`) are withheld to avoid misleading calculations.

## 6. Evidence-Based Observations

Deterministic non-AI insights compare variations over the selected period:
- Flags variations below `1,000` impressions as `insufficient_impressions`.
- Notes higher CTR / lower CPC / lower CPA / higher ROAS only when ≥ 2 variations meet the impression threshold.
- Explicitly states no statistical significance test was applied and never speculates on *why* a hook outperformed another.
