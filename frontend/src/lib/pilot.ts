import { apiFetch } from "@/lib/api";

export interface OnboardingStep {
  step_number: number;
  key: string;
  title: string;
  why: string;
  href: string;
  completed: boolean;
  count: number;
}

export interface OnboardingProgressResponse {
  workspace_id: string;
  completed_steps: number;
  total_steps: number;
  progress_percent: number;
  next_step_key: string | null;
  steps: OnboardingStep[];
}

export interface PilotMetricsResponse {
  workspace_id: string;
  workspace_created_at: string;
  workspace_activated: boolean;
  time_to_first_generation_seconds: number | null;
  time_to_first_approval_seconds: number | null;
  time_to_first_export_seconds: number | null;
  second_creative_test_initiated: boolean;
  second_product_added: boolean;
  repeat_usage_within_30_days: boolean;
  distinct_active_days_30d: number;
}

export type FeedbackCategory =
  | "onboarding"
  | "creative_quality"
  | "generated_hooks"
  | "caption_accuracy"
  | "video_rendering"
  | "export_experience"
  | "overall_usefulness";

export interface FeedbackRecord {
  id: string;
  workspace_id: string;
  category: FeedbackCategory;
  rating: number;
  comment: string;
  product_id: string | null;
  creative_brief_id: string | null;
  export_record_id: string | null;
  created_at: string;
}

export const pilotApi = {
  onboarding(workspaceId: string) {
    return apiFetch<OnboardingProgressResponse>("/pilot/onboarding", { workspaceId });
  },
  metrics(workspaceId: string) {
    return apiFetch<PilotMetricsResponse>("/pilot/metrics", { workspaceId });
  },
  listFeedback(workspaceId: string) {
    return apiFetch<FeedbackRecord[]>("/pilot/feedback", { workspaceId });
  },
  submitFeedback(
    workspaceId: string,
    payload: {
      category: FeedbackCategory;
      rating: number;
      comment?: string;
      product_id?: string | null;
      creative_brief_id?: string | null;
      export_record_id?: string | null;
    }
  ) {
    return apiFetch<FeedbackRecord>("/pilot/feedback", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
};

export function formatDurationCompact(seconds: number | null): string {
  if (seconds === null) return "—";
  if (seconds < 60) return `${seconds}s`;
  const mins = Math.floor(seconds / 60);
  if (mins < 60) return `${mins}m`;
  const hrs = Math.floor(mins / 60);
  return `${hrs}h ${mins % 60}m`;
}
