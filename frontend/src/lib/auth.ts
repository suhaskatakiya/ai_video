import { apiFetch } from "@/lib/api";

export type WorkspaceRole = "OWNER" | "ADMIN" | "EDITOR" | "VIEWER";
export type WorkspacePlan = "starter" | "agency";
export type WorkspaceStatus = "active" | "suspended" | "archived";

export interface UserPublic {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  email_verified: boolean;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceSummary {
  id: string;
  name: string;
  slug: string;
  owner_id: string;
  plan: WorkspacePlan;
  status: WorkspaceStatus;
  role: WorkspaceRole | null;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceMemberRecord {
  id: string;
  workspace_id: string;
  user_id: string;
  role: WorkspaceRole;
  joined_at: string;
  user: {
    id: string;
    email: string;
    full_name: string;
  };
}

export interface AuthSessionResponse {
  user: UserPublic;
  workspaces: WorkspaceSummary[];
  default_workspace: WorkspaceSummary | null;
  access_token_expires_at: string;
  token_type: string;
}

export interface AuthMeResponse {
  user: UserPublic;
  workspaces: WorkspaceSummary[];
}

export interface RegisterPayload {
  email: string;
  full_name: string;
  password: string;
  workspace_name?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export const authApi = {
  register(payload: RegisterPayload) {
    return apiFetch<AuthSessionResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuthRefresh: true,
    });
  },
  login(payload: LoginPayload) {
    return apiFetch<AuthSessionResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuthRefresh: true,
    });
  },
  logout() {
    return apiFetch<{ status: string }>("/auth/logout", {
      method: "POST",
      skipAuthRefresh: true,
    });
  },
  me() {
    return apiFetch<AuthMeResponse>("/auth/me", { method: "GET" });
  },
};

export const workspaceApi = {
  list() {
    return apiFetch<WorkspaceSummary[]>("/workspaces", { method: "GET" });
  },
  create(name: string) {
    return apiFetch<WorkspaceSummary>("/workspaces", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  },
  update(workspaceId: string, payload: { name?: string; status?: WorkspaceStatus }) {
    return apiFetch<WorkspaceSummary>(`/workspaces/${workspaceId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  listMembers(workspaceId: string) {
    return apiFetch<WorkspaceMemberRecord[]>(`/workspaces/${workspaceId}/members`, {
      method: "GET",
    });
  },
};

export function validatePasswordClient(password: string): string | null {
  if (password.length < 10) return "Password must be at least 10 characters long.";
  if (!/[a-z]/.test(password)) return "Include at least one lowercase letter.";
  if (!/[A-Z]/.test(password)) return "Include at least one uppercase letter.";
  if (!/\d/.test(password)) return "Include at least one number.";
  if (!/[^A-Za-z0-9]/.test(password)) return "Include at least one special character.";
  return null;
}
