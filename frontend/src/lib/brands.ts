import { apiFetch } from "@/lib/api";

export interface BrandRecord {
  id: string;
  workspace_id: string;
  name: string;
  slug: string;
  description: string | null;
  website_url: string | null;
  logo_asset_id: string | null;
  primary_color: string | null;
  secondary_color: string | null;
  tone_of_voice: string | null;
  target_audience: string | null;
  prohibited_claims: string[];
  brand_guidelines: string | null;
  product_count: number;
  asset_count: number;
  created_at: string;
  updated_at: string;
}

export interface BrandListResponse {
  items: BrandRecord[];
  brand_limit: number | null;
  brand_count: number;
}

export interface BrandWritePayload {
  name: string;
  description?: string | null;
  website_url?: string | null;
  primary_color?: string | null;
  secondary_color?: string | null;
  tone_of_voice?: string | null;
  target_audience?: string | null;
  prohibited_claims?: string[];
  brand_guidelines?: string | null;
}

export const brandsApi = {
  list(workspaceId: string) {
    return apiFetch<BrandListResponse>("/brands", { workspaceId });
  },
  get(workspaceId: string, brandId: string) {
    return apiFetch<BrandRecord>(`/brands/${brandId}`, { workspaceId });
  },
  create(workspaceId: string, payload: BrandWritePayload) {
    return apiFetch<BrandRecord>("/brands", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  update(workspaceId: string, brandId: string, payload: Partial<BrandWritePayload>) {
    return apiFetch<BrandRecord>(`/brands/${brandId}`, {
      method: "PATCH",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  remove(workspaceId: string, brandId: string) {
    return apiFetch<void>(`/brands/${brandId}`, {
      method: "DELETE",
      workspaceId,
    });
  },
};
