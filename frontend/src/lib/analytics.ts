import { apiFetch } from "@/lib/api";

export interface CalculatedMetrics {
  ctr_percent: number | null;
  cpc: number | null;
  cpm: number | null;
  conversion_rate_percent: number | null;
  cpa: number | null;
  roas: number | null;
}

export interface MetricTotals {
  spend: number;
  impressions: number;
  reach: number | null;
  link_clicks: number | null;
  total_clicks: number | null;
  video_views: number | null;
  conversions: number | null;
  conversion_value: number | null;
  snapshot_count: number;
}

export interface AnalyticsOverviewResponse {
  start_date: string | null;
  end_date: string | null;
  currency: string | null;
  mixed_currencies: boolean;
  totals: MetricTotals;
  calculated: CalculatedMetrics;
  has_data: boolean;
  imports_count: number;
  variations_tracked: number;
}

export interface VariationMetricSummary {
  variation_id: string;
  variation_index: number;
  opening_hook: string;
  creative_angle: string | null;
  cta: string;
  brand_id: string;
  brand_name: string;
  product_id: string;
  product_name: string;
  creative_brief_id: string;
  brief_title: string;
  export_record_id: string | null;
  export_preview_url: string | null;
  currency: string | null;
  mixed_currencies: boolean;
  totals: MetricTotals;
  calculated: CalculatedMetrics;
  first_reporting_date: string | null;
  last_reporting_date: string | null;
}

export interface CreativeInsight {
  kind:
    | "higher_ctr"
    | "lower_cpc"
    | "lower_cpa"
    | "higher_roas"
    | "insufficient_impressions"
    | "missing_conversions"
    | "mixed_currencies";
  message: string;
  reporting_period: string;
  variation_id: string | null;
}

export interface CreativeComparisonResponse {
  product_id: string | null;
  creative_brief_id: string | null;
  start_date: string | null;
  end_date: string | null;
  currency: string | null;
  mixed_currencies: boolean;
  min_impressions_for_comparison: number;
  variations: VariationMetricSummary[];
  insights: CreativeInsight[];
}

export interface MappableVariationItem {
  variation_id: string;
  variation_index: number;
  opening_hook: string;
  brand_id: string;
  brand_name: string;
  product_id: string;
  product_name: string;
  creative_brief_id: string;
  brief_title: string;
  exports: Array<{ export_id: string; aspect_ratio: string; created_at: string }>;
}

export interface CsvPreviewResponse {
  filename: string;
  headers: string[];
  suggested_mapping: Record<string, string | null>;
  sample_rows: Array<Record<string, string>>;
  total_rows: number;
  distinct_ad_identifiers: string[];
  file_sha256: string;
}

export interface AnalyticsImportRecord {
  id: string;
  workspace_id: string;
  source: string;
  original_filename: string;
  file_sha256: string;
  currency: string;
  status: string;
  total_rows: number;
  imported_rows: number;
  updated_rows: number;
  skipped_rows: number;
  error_rows: number;
  column_mapping: Record<string, string | null>;
  row_errors: Array<{ row_number: number; message: string }>;
  created_at: string;
}

export interface AnalyticsFilterParams {
  start_date?: string;
  end_date?: string;
  product_id?: string;
  creative_brief_id?: string;
}

function buildQs(params: AnalyticsFilterParams): string {
  const qs = new URLSearchParams();
  if (params.start_date) qs.set("start_date", params.start_date);
  if (params.end_date) qs.set("end_date", params.end_date);
  if (params.product_id) qs.set("product_id", params.product_id);
  if (params.creative_brief_id) qs.set("creative_brief_id", params.creative_brief_id);
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export const analyticsApi = {
  overview(workspaceId: string, params: AnalyticsFilterParams = {}) {
    return apiFetch<AnalyticsOverviewResponse>(`/analytics/overview${buildQs(params)}`, {
      workspaceId,
    });
  },
  comparison(workspaceId: string, params: AnalyticsFilterParams = {}) {
    return apiFetch<CreativeComparisonResponse>(
      `/analytics/creative-comparison${buildQs(params)}`,
      { workspaceId }
    );
  },
  mappableVariations(workspaceId: string) {
    return apiFetch<MappableVariationItem[]>("/analytics/mappable-variations", { workspaceId });
  },
  imports(workspaceId: string) {
    return apiFetch<AnalyticsImportRecord[]>("/analytics/imports", { workspaceId });
  },
  previewCsv(workspaceId: string, payload: { filename: string; csv_content: string }) {
    return apiFetch<CsvPreviewResponse>("/analytics/imports/preview", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  importCsv(
    workspaceId: string,
    payload: {
      filename: string;
      csv_content: string;
      default_currency: string;
      column_mapping: Record<string, string | null>;
      ad_identifier_map: Record<string, { variation_id: string; export_record_id?: string | null }>;
      default_variation_id?: string | null;
      default_export_record_id?: string | null;
      allow_reimport?: boolean;
    }
  ) {
    return apiFetch<AnalyticsImportRecord>("/analytics/imports", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
};
