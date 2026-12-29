export const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME || "FrameTest AI";
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");
export const API_V1_PREFIX = (process.env.NEXT_PUBLIC_API_V1_PREFIX || "/api/v1").replace(
  /\/$/,
  ""
);

export const CSRF_COOKIE_NAME = "ft_csrf_token";
export const CSRF_HEADER_NAME = "X-CSRF-Token";
const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export interface BackendHealthPayload {
  status: string;
  service: string;
  version: string;
  environment: string;
  phase: string;
  timestamp: string;
  database_detail?: string | null;
  integrations: Record<string, string>;
}

export interface ApiErrorBody {
  error?: {
    code?: string;
    message?: string;
    request_id?: string;
    details?: {
      fields?: Array<{ loc?: Array<string | number>; msg?: string; type?: string }>;
      [key: string]: unknown;
    };
  };
}

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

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

export const COMMERCIAL_OFFER = {
  starter: {
    name: "Brand Starter",
    brandsLimit: 1,
    monthlyExports: 12,
    monthlyBriefs: 3,
    approvalQueues: 1,
  },
  agency: {
    name: "Agency",
    approvalQueues: 5,
  },
} as const;

export function getApiUrl(path: string): string {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${API_V1_PREFIX}${normalized}`;
}

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = document.cookie.match(new RegExp(`(?:^|; )${escaped}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

function extractErrorMessage(body: ApiErrorBody | null, fallbackStatus: number): ApiError {
  const err = body?.error;
  const fieldMessages = err?.details?.fields
    ?.map((f) => f.msg)
    .filter((m): m is string => Boolean(m));
  const message =
    (fieldMessages && fieldMessages.length > 0 ? fieldMessages[0] : err?.message) ||
    `Request failed (${fallbackStatus}).`;
  return new ApiError(fallbackStatus, err?.code || `http_${fallbackStatus}`, message, err?.details);
}

let refreshInFlight: Promise<boolean> | null = null;

async function tryRefreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    try {
      const headers = new Headers();
      const csrf = readCookie(CSRF_COOKIE_NAME);
      if (csrf) headers.set(CSRF_HEADER_NAME, csrf);
      const res = await fetch(getApiUrl("/auth/refresh"), {
        method: "POST",
        credentials: "include",
        headers,
      });
      return res.ok;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

interface ApiFetchOptions extends RequestInit {
  skipAuthRefresh?: boolean;
  workspaceId?: string;
}

/**
 * Credentialed API helper using HttpOnly cookies + automatic double-submit CSRF header.
 * Never reads or stores authentication tokens in localStorage.
 */
export async function apiFetch<T>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  const { skipAuthRefresh = false, workspaceId, headers: rawHeaders, ...rest } = options;
  const method = (rest.method || "GET").toUpperCase();
  const headers = new Headers(rawHeaders);

  if (workspaceId && !headers.has("X-Workspace-ID")) {
    headers.set("X-Workspace-ID", workspaceId);
  }

  if (rest.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (MUTATING_METHODS.has(method)) {
    const csrfToken = readCookie(CSRF_COOKIE_NAME);
    if (csrfToken && !headers.has(CSRF_HEADER_NAME)) {
      headers.set(CSRF_HEADER_NAME, csrfToken);
    }
  }

  const res = await fetch(getApiUrl(path), {
    ...rest,
    method,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  if (res.status === 401 && !skipAuthRefresh && !path.startsWith("/auth/")) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      return apiFetch<T>(path, { ...options, skipAuthRefresh: true });
    }
  }

  if (!res.ok) {
    let body: ApiErrorBody | null = null;
    try {
      body = (await res.json()) as ApiErrorBody;
    } catch {
      body = null;
    }
    throw extractErrorMessage(body, res.status);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export async function fetchBackendHealth(signal?: AbortSignal): Promise<BackendHealthPayload> {
  const res = await fetch(getApiUrl("/health"), {
    method: "GET",
    cache: "no-store",
    signal,
  });
  if (!res.ok) {
    throw new Error(`Health check responded with ${res.status}`);
  }
  return res.json() as Promise<BackendHealthPayload>;
}
