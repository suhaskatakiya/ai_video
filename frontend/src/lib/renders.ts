import { apiFetch } from "@/lib/api";

export type AspectRatio = "9:16" | "4:5" | "1:1" | "16:9";
export type RenderJobStatus = "queued" | "processing" | "completed" | "failed" | "cancelled";

export const ASPECT_RATIO_OPTIONS: Array<{ value: AspectRatio; label: string }> = [
  { value: "9:16", label: "9:16 Vertical (1080×1920)" },
  { value: "4:5", label: "4:5 Portrait (1080×1350)" },
  { value: "1:1", label: "1:1 Square (1080×1080)" },
  { value: "16:9", label: "16:9 Landscape (1920×1080)" },
];

export interface RenderQuotaResponse {
  plan: string;
  billing_period_month: string;
  used: number;
  limit: number | null;
  remaining: number | null;
  total_completed_exports: number;
}

export interface RenderJobRecord {
  id: string;
  workspace_id: string;
  brand_id: string;
  brand_name: string | null;
  product_id: string;
  product_name: string | null;
  creative_brief_id: string;
  brief_title: string | null;
  variation_id: string;
  approval_item_id: string;
  source_media_id: string;
  output_media_id: string | null;
  status: RenderJobStatus;
  aspect_ratio: AspectRatio;
  source_checksum: string;
  output_checksum: string | null;
  progress: number;
  attempts: number;
  max_attempts: number;
  billing_period_month: string;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExportRecord {
  id: string;
  workspace_id: string;
  brand_id: string;
  brand_name: string | null;
  product_id: string;
  product_name: string | null;
  creative_brief_id: string;
  brief_title: string | null;
  variation_id: string;
  variation_hook: string | null;
  variation_index: number | null;
  approval_item_id: string;
  source_media_id: string;
  render_job_id: string;
  output_media_id: string;
  export_format: string;
  aspect_ratio: AspectRatio;
  width: number;
  height: number;
  file_size: number;
  duration_seconds: number;
  sha256_checksum: string;
  billing_period_month: string;
  preview_url: string | null;
  created_at: string;
}

export interface ExportDownloadResponse {
  export_id: string;
  download_url: string;
  expires_in_seconds: number;
  filename: string;
}

export interface ExportStatsResponse {
  total_exports: number;
  exports_this_month: number;
  monthly_limit: number | null;
  remaining_quota: number | null;
  queued_jobs: number;
  processing_jobs: number;
  failed_jobs: number;
  billing_period_month: string;
}

export const rendersApi = {
  quota(workspaceId: string) {
    return apiFetch<RenderQuotaResponse>("/renders/quota", { workspaceId });
  },
  list(workspaceId: string, status?: RenderJobStatus | "") {
    const qs = status ? `?status=${status}` : "";
    return apiFetch<RenderJobRecord[]>(`/renders${qs}`, { workspaceId });
  },
  create(
    workspaceId: string,
    payload: {
      approval_item_id: string;
      variation_id: string;
      source_media_id: string;
      aspect_ratio: AspectRatio;
      fit_mode?: "cover" | "contain";
      preserve_original_audio?: boolean;
      idempotency_key?: string;
    }
  ) {
    return apiFetch<RenderJobRecord>("/renders", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  retry(workspaceId: string, jobId: string) {
    return apiFetch<RenderJobRecord>(`/renders/${jobId}/retry`, {
      method: "POST",
      workspaceId,
    });
  },
  cancel(workspaceId: string, jobId: string) {
    return apiFetch<RenderJobRecord>(`/renders/${jobId}/cancel`, {
      method: "POST",
      workspaceId,
    });
  },
};

export const exportsApi = {
  stats(workspaceId: string) {
    return apiFetch<ExportStatsResponse>("/exports/stats", { workspaceId });
  },
  list(workspaceId: string) {
    return apiFetch<ExportRecord[]>("/exports", { workspaceId });
  },
  downloadUrl(workspaceId: string, exportId: string) {
    return apiFetch<ExportDownloadResponse>(`/exports/${exportId}/download`, { workspaceId });
  },
};
