import { apiFetch } from "@/lib/api";

export type MediaType =
  | "product_demo_video"
  | "product_packshot_image"
  | "brand_logo"
  | "supporting_asset"
  | "exported_video";

export type UploadStatus = "pending" | "uploaded" | "failed";
export type UsageRightsStatus = "unconfirmed" | "merchant_confirmed";

export interface MediaAssetRecord {
  id: string;
  workspace_id: string;
  brand_id: string;
  brand_name: string | null;
  product_id: string | null;
  product_name: string | null;
  original_filename: string;
  storage_key: string;
  content_type: string;
  file_size: number;
  sha256_checksum: string | null;
  media_type: MediaType;
  width: number | null;
  height: number | null;
  duration_seconds: number | null;
  upload_status: UploadStatus;
  usage_rights_status: UsageRightsStatus;
  rights_confirmation: boolean;
  preview_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface UploadInitPayload {
  brand_id: string;
  product_id?: string | null;
  filename: string;
  content_type: string;
  file_size: number;
  media_type: MediaType;
  sha256_checksum?: string | null;
  rights_confirmation: boolean;
}

export interface UploadInitResponse {
  asset_id: string;
  storage_key: string;
  upload_url: string;
  method: string;
  headers: Record<string, string>;
  expires_in_seconds: number;
  upload_status: UploadStatus;
}

export interface AssetFilters {
  brand_id?: string;
  product_id?: string;
  media_type?: MediaType | "";
  upload_status?: UploadStatus | "";
}

export const assetsApi = {
  list(workspaceId: string, filters: AssetFilters = {}) {
    const params = new URLSearchParams();
    if (filters.brand_id) params.set("brand_id", filters.brand_id);
    if (filters.product_id) params.set("product_id", filters.product_id);
    if (filters.media_type) params.set("media_type", filters.media_type);
    if (filters.upload_status) params.set("upload_status", filters.upload_status);
    const qs = params.toString();
    return apiFetch<MediaAssetRecord[]>(`/assets${qs ? `?${qs}` : ""}`, { workspaceId });
  },
  initUpload(workspaceId: string, payload: UploadInitPayload) {
    return apiFetch<UploadInitResponse>("/assets/upload-init", {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  completeUpload(
    workspaceId: string,
    assetId: string,
    payload: {
      sha256_checksum?: string | null;
      width?: number | null;
      height?: number | null;
      duration_seconds?: number | null;
    }
  ) {
    return apiFetch<MediaAssetRecord>(`/assets/${assetId}/complete`, {
      method: "POST",
      workspaceId,
      body: JSON.stringify(payload),
    });
  },
  remove(workspaceId: string, assetId: string) {
    return apiFetch<void>(`/assets/${assetId}`, {
      method: "DELETE",
      workspaceId,
    });
  },
};

export async function computeFileSha256(file: File): Promise<string> {
  const buffer = await file.arrayBuffer();
  const hashBuffer = await crypto.subtle.digest("SHA-256", buffer);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function uploadDirectToPresignedUrl(
  target: UploadInitResponse,
  file: File,
  onProgress?: (percent: number) => void
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(target.method || "PUT", target.upload_url, true);

    Object.entries(target.headers || {}).forEach(([k, v]) => {
      xhr.setRequestHeader(k, v);
    });

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.(100);
        resolve();
      } else {
        reject(new Error(`Object storage rejected upload (HTTP ${xhr.status}).`));
      }
    };
    xhr.onerror = () => reject(new Error("Network error while uploading directly to object storage."));
    xhr.send(file);
  });
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
