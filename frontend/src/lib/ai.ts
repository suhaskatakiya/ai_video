import { apiFetch } from "@/lib/api";

export type CreativePlatform =
  | "instagram_reels"
  | "tiktok"
  | "youtube_shorts"
  | "meta_feed"
  | "pinterest"
  | "youtube_landscape";

export type BriefStatus =
  | "draft"
  | "generated"
  | "needs_review"
  | "insufficient_evidence"
  | "archived";

export type VariationValidationStatus =
  | "passed"
  | "warnings"
  | "blocked"
  | "insufficient_evidence";

export interface CaptionSegment {
  order: number;
  start_seconds: number;
  end_seconds: number;
  text: string;
}

export interface ValidationIssue {
  severity: "error" | "warning";
  code: string;
  field: string;
  message: string;
  matched_text?: string | null;
}

export interface AdVariationRecord {
  id: string;
  workspace_id: string;
  brief_id: string;
  generation_run_id: string;
  variation_index: number;
  opening_hook: string;
  caption_sequence: CaptionSegment[];
  cta: string;
  creative_angle: string;
  rationale: string;
  claims_used: string[];
  validation_status: VariationValidationStatus;
  validation_issues: ValidationIssue[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AIGenerationRunRecord {
  id: string;
  workspace_id: string;
  brief_id: string;
  triggered_by_user_id: string | null;
  run_number: number;
  provider: string;
  model: string;
  prompt_version: string;
  status: "running" | "completed" | "insufficient_evidence" | "failed";
  prompt_injection_flags: string[];
  validation_summary: Record<string, unknown> | null;
  insufficient_evidence: boolean;
  error_code: string | null;
  error_message: string | null;
  token_usage: Record<string, unknown> | null;
  latency_ms: number | null;
  created_at: string;
  variations: AdVariationRecord[];
}

export interface CreativeBriefRecord {
  id: string;
  workspace_id: string;
  brand_id: string;
  brand_name: string | null;
  product_id: string;
  product_name: string | null;
  product_sku: string | null;
  source_demo_asset_id: string | null;
  created_by_user_id: string | null;
  title: string;
  campaign_objective: string;
  target_audience: string | null;
  platform: CreativePlatform;
  tone: string | null;
  creative_angle: string | null;
  instructions: string | null;
  status: BriefStatus;
  billing_period_month: string;
  verified_fact_count: number;
  approved_claim_count: number;
  prohibited_claim_count: number;
  run_count: number;
  active_variations: AdVariationRecord[];
  created_at: string;
  updated_at: string;
}

export interface BriefQuotaResponse {
  plan: string;
  billing_period_month: string;
  used: number;
  limit: number | null;
  remaining: number | null;
}

export interface GenerateVariationsResult {
  brief: CreativeBriefRecord;
  run: AIGenerationRunRecord;
  variations: AdVariationRecord[];
}

export interface AIStatusResponse {
  module: string;
  status: string;
  summary: string;
}

export interface BriefCreatePayload {
  brand_id: string;
  product_id: string;
  source_demo_asset_id?: string | null;
  title: string;
  campaign_objective: string;
  target_audience?: string | null;
  platform: CreativePlatform;
  tone?: string | null;
  creative_angle?: string | null;
  instructions?: string | null;
}

export const PLATFORM_LABELS: Record<CreativePlatform, string> = {
  instagram_reels: "Instagram Reels (9:16)",
  tiktok: "TikTok (9:16)",
  youtube_shorts: "YouTube Shorts (9:16)",
  meta_feed: "Meta Feed (4:5 / 1:1)",
  pinterest: "Pinterest (4:5)",
  youtube_landscape: "YouTube Landscape (16:9)",
};

export const aiApi = {
  status() {
    return apiFetch<AIStatusResponse>("/ai/status", { skipAuthRefresh: true });
  },
  quota(workspaceId: string) {
    return apiFetch<BriefQuotaResponse>("/ai/quota", { workspaceId });
  },
  listBriefs(workspaceId: string) {
    return apiFetch<CreativeBriefRecord[]>("/ai/briefs", { workspaceId });
  },
  getBrief(workspaceId: string, briefId: string) {
    return apiFetch<CreativeBriefRecord>(`/ai/briefs/${briefId}`, { workspaceId });
  },
  createBrief(workspaceId: string, payload: BriefCreatePayload) {
    return apiFetch<CreativeBriefRecord>("/ai/briefs", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  updateBrief(
    workspaceId: string,
    briefId: string,
    payload: Partial<Omit<BriefCreatePayload, "brand_id" | "product_id">>
  ) {
    return apiFetch<CreativeBriefRecord>(`/ai/briefs/${briefId}`, {
      method: "PATCH",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  deleteBrief(workspaceId: string, briefId: string) {
    return apiFetch<void>(`/ai/briefs/${briefId}`, {
      method: "DELETE",
      workspaceId,
    });
  },
  generate(workspaceId: string, briefId: string) {
    return apiFetch<GenerateVariationsResult>(`/ai/briefs/${briefId}/generate`, {
      method: "POST",
      workspaceId,
    });
  },
  listRuns(workspaceId: string, briefId: string) {
    return apiFetch<AIGenerationRunRecord[]>(`/ai/briefs/${briefId}/runs`, { workspaceId });
  },
};
