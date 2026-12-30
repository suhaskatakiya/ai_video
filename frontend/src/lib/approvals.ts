import { apiFetch } from "@/lib/api";
import type { CaptionSegment, ValidationIssue, VariationValidationStatus } from "@/lib/ai";

export type ApprovalState = "pending_review" | "changes_requested" | "approved" | "rejected";
export type CommentType = "comment" | "change_request" | "rejection" | "override" | "submission";

export interface AuthenticityChecklist {
  product_matches_actual: boolean;
  claims_supported_by_facts: boolean;
  captions_accurate: boolean;
  no_invented_claims: boolean;
  brand_tone_respected: boolean;
  media_rights_confirmed: boolean;
}

export const AUTHENTICITY_CHECKLIST_ITEMS: Array<{
  key: keyof AuthenticityChecklist;
  label: string;
}> = [
  { key: "product_matches_actual", label: "Product shown matches the actual product" },
  {
    key: "claims_supported_by_facts",
    label: "Advertising claims are supported by approved facts",
  },
  { key: "captions_accurate", label: "Captions accurately represent the demonstration" },
  {
    key: "no_invented_claims",
    label: "No invented certifications, statistics, or guarantees",
  },
  {
    key: "brand_tone_respected",
    label: "Brand tone and prohibited-claim requirements are respected",
  },
  {
    key: "media_rights_confirmed",
    label: "Product footage and media usage rights are confirmed",
  },
];

export interface EmptyChecklist extends AuthenticityChecklist {}

export const INITIAL_CHECKLIST: AuthenticityChecklist = {
  product_matches_actual: false,
  claims_supported_by_facts: false,
  captions_accurate: false,
  no_invented_claims: false,
  brand_tone_respected: false,
  media_rights_confirmed: false,
};

export interface ActorSummary {
  id: string;
  full_name: string;
  email: string;
}

export interface ApprovalQuotaResponse {
  plan: string;
  used: number;
  limit: number;
  remaining: number;
}

export interface ApprovalQueueRecord {
  id: string;
  workspace_id: string;
  brand_id: string | null;
  brand_name: string | null;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
  pending_count: number;
  changes_requested_count: number;
  approved_count: number;
  rejected_count: number;
  total_count: number;
  created_at: string;
  updated_at: string;
}

export interface ApprovalQueueListResponse {
  items: ApprovalQueueRecord[];
  quota: ApprovalQuotaResponse;
}

export interface VariationPreview {
  id: string;
  brief_id: string;
  brief_title: string | null;
  brand_name: string | null;
  product_name: string | null;
  variation_index: number;
  opening_hook: string;
  caption_sequence: CaptionSegment[];
  cta: string;
  creative_angle: string;
  rationale: string;
  claims_used: string[];
  validation_status: VariationValidationStatus;
  validation_issues: ValidationIssue[];
}

export interface ReviewCommentRecord {
  id: string;
  approval_item_id: string;
  body: string;
  timestamp_seconds: number | null;
  comment_type: CommentType;
  author: ActorSummary | null;
  created_at: string;
}

export interface ApprovalHistoryEventRecord {
  id: string;
  approval_item_id: string;
  action: string;
  from_state: string | null;
  to_state: string | null;
  reason: string | null;
  metadata_json: Record<string, unknown>;
  actor: ActorSummary | null;
  created_at: string;
}

export interface ApprovalItemRecord {
  id: string;
  workspace_id: string;
  queue_id: string;
  queue_name: string | null;
  variation_id: string;
  state: ApprovalState;
  submission_count: number;
  latest_feedback: string | null;
  authenticity_checklist: Record<string, boolean> | null;
  override_used: boolean;
  override_reason: string | null;
  submitted_by: ActorSummary | null;
  decided_by: ActorSummary | null;
  override_by: ActorSummary | null;
  submitted_at: string;
  decided_at: string | null;
  created_at: string;
  updated_at: string;
  variation: VariationPreview | null;
  comment_count: number;
}

export interface ApprovalItemDetailRecord extends ApprovalItemRecord {
  comments: ReviewCommentRecord[];
  history: ApprovalHistoryEventRecord[];
}

export const approvalsApi = {
  listQueues(workspaceId: string) {
    return apiFetch<ApprovalQueueListResponse>("/approvals/queues", { workspaceId });
  },
  createQueue(
    workspaceId: string,
    payload: { name: string; description?: string | null; brand_id?: string | null }
  ) {
    return apiFetch<ApprovalQueueRecord>("/approvals/queues", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  deleteQueue(workspaceId: string, queueId: string) {
    return apiFetch<void>(`/approvals/queues/${queueId}`, {
      method: "DELETE",
      workspaceId,
    });
  },
  submitVariation(
    workspaceId: string,
    payload: { queue_id: string; variation_id: string; note?: string | null }
  ) {
    return apiFetch<ApprovalItemDetailRecord>("/approvals/items", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  listQueueItems(workspaceId: string, queueId: string, state?: ApprovalState | "") {
    const qs = state ? `?state=${state}` : "";
    return apiFetch<ApprovalItemRecord[]>(`/approvals/queues/${queueId}/items${qs}`, {
      workspaceId,
    });
  },
  getItemDetail(workspaceId: string, itemId: string) {
    return apiFetch<ApprovalItemDetailRecord>(`/approvals/items/${itemId}`, { workspaceId });
  },
  approve(
    workspaceId: string,
    itemId: string,
    payload: {
      checklist: AuthenticityChecklist;
      comment?: string | null;
      override_blocked?: boolean;
      override_reason?: string | null;
    }
  ) {
    return apiFetch<ApprovalItemDetailRecord>(`/approvals/items/${itemId}/approve`, {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  requestChanges(
    workspaceId: string,
    itemId: string,
    payload: { feedback: string; timestamp_seconds?: number | null }
  ) {
    return apiFetch<ApprovalItemDetailRecord>(`/approvals/items/${itemId}/request-changes`, {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  reject(workspaceId: string, itemId: string, payload: { reason: string }) {
    return apiFetch<ApprovalItemDetailRecord>(`/approvals/items/${itemId}/reject`, {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  resubmit(workspaceId: string, itemId: string, payload: { note?: string | null }) {
    return apiFetch<ApprovalItemDetailRecord>(`/approvals/items/${itemId}/resubmit`, {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  addComment(
    workspaceId: string,
    itemId: string,
    payload: { body: string; timestamp_seconds?: number | null }
  ) {
    return apiFetch<ReviewCommentRecord>(`/approvals/items/${itemId}/comments`, {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
};
