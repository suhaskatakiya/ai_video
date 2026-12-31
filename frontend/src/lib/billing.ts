import { apiFetch } from "@/lib/api";

export interface PlanDefinition {
  code: "starter" | "agency";
  name: string;
  availability: "initial_offer" | "coming_soon";
  brands_limit: number | null;
  monthly_captioned_exports: number | null;
  monthly_creative_briefs: number | null;
  approval_queues: number;
  highlights: string[];
}

export interface UsageBreakdown {
  billing_period_month: string;
  brands_used: number;
  brands_limit: number | null;
  briefs_used: number;
  briefs_limit: number | null;
  approval_queues_used: number;
  approval_queues_limit: number;
  exports_used: number;
  exports_limit: number | null;
}

export interface SubscriptionSummary {
  id: string;
  workspace_id: string;
  plan_code: string;
  status: string;
  billing_interval: string | null;
  current_period_start: string | null;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
  canceled_at: string | null;
  entitlement_state: "active" | "grace_period" | "payment_required" | "free_fallback";
  updated_at: string;
}

export interface BillingSummaryResponse {
  workspace_id: string;
  current_plan: string;
  workspace_status: string;
  stripe_configured: boolean;
  stripe_webhook_configured: boolean;
  starter_price_configured: boolean;
  agency_price_configured: boolean;
  has_billing_customer: boolean;
  entitlement_state: "active" | "grace_period" | "payment_required" | "default_plan";
  entitlement_notice: string | null;
  subscription: SubscriptionSummary | null;
  usage: UsageBreakdown;
  available_plans: PlanDefinition[];
}

export interface CheckoutSessionResponse {
  session_id: string;
  checkout_url: string;
  plan_code: "starter" | "agency";
}

export interface PortalSessionResponse {
  portal_url: string;
}

export const billingApi = {
  summary(workspaceId: string) {
    return apiFetch<BillingSummaryResponse>("/billing/summary", { workspaceId });
  },
  createCheckout(workspaceId: string, planCode: "starter" | "agency") {
    return apiFetch<CheckoutSessionResponse>("/billing/checkout", {
      method: "POST",
      workspaceId,
      body: JSON.stringify({ plan_code: planCode }),
    });
  },
  createPortal(workspaceId: string) {
    return apiFetch<PortalSessionResponse>("/billing/portal", {
      method: "POST",
      workspaceId,
    });
  },
};
