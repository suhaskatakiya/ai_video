import { apiFetch } from "@/lib/api";

export type ProductStatus = "draft" | "active" | "archived";

export interface VerifiedFact {
  label: string;
  value: string;
  source_note?: string | null;
}

export interface ProductRecord {
  id: string;
  workspace_id: string;
  brand_id: string;
  brand_name: string | null;
  sku: string;
  name: string;
  description: string | null;
  product_url: string | null;
  category: string | null;
  current_price: string | null;
  currency: string;
  verified_facts: VerifiedFact[];
  approved_claims: string[];
  prohibited_claims: string[];
  status: ProductStatus;
  asset_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProductCreatePayload {
  brand_id: string;
  sku: string;
  name: string;
  description?: string | null;
  product_url?: string | null;
  category?: string | null;
  current_price?: number | null;
  currency?: string;
  verified_facts?: VerifiedFact[];
  approved_claims?: string[];
  prohibited_claims?: string[];
  status?: ProductStatus;
}

export interface ProductFilters {
  brand_id?: string;
  status?: ProductStatus | "";
  search?: string;
}

export const productsApi = {
  list(workspaceId: string, filters: ProductFilters = {}) {
    const params = new URLSearchParams();
    if (filters.brand_id) params.set("brand_id", filters.brand_id);
    if (filters.status) params.set("status", filters.status);
    if (filters.search && filters.search.trim()) params.set("search", filters.search.trim());
    const qs = params.toString();
    return apiFetch<ProductRecord[]>(`/products${qs ? `?${qs}` : ""}`, { workspaceId });
  },
  get(workspaceId: string, productId: string) {
    return apiFetch<ProductRecord>(`/products/${productId}`, { workspaceId });
  },
  create(workspaceId: string, payload: ProductCreatePayload) {
    return apiFetch<ProductRecord>("/products", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  update(workspaceId: string, productId: string, payload: Partial<ProductCreatePayload>) {
    return apiFetch<ProductRecord>(`/products/${productId}`, {
      method: "PATCH",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  remove(workspaceId: string, productId: string) {
    return apiFetch<void>(`/products/${productId}`, {
      method: "DELETE",
      workspaceId,
    });
  },
};
