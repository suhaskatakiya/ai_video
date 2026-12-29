"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { usePathname, useRouter } from "next/navigation";

import { LogoMark } from "@/components/brand/LogoMark";
import { ApiError } from "@/lib/api";
import { authApi, workspaceApi, type UserPublic, type WorkspaceSummary } from "@/lib/auth";

interface AuthContextValue {
  user: UserPublic | null;
  workspaces: WorkspaceSummary[];
  activeWorkspace: WorkspaceSummary | null;
  isLoading: boolean;
  error: string | null;
  setActiveWorkspaceId: (workspaceId: string) => void;
  refreshSession: () => Promise<void>;
  createWorkspace: (name: string) => Promise<WorkspaceSummary>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const ACTIVE_WORKSPACE_KEY = "ft_active_workspace_id";

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<UserPublic | null>(null);
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceIdState] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const selectWorkspace = useCallback((list: WorkspaceSummary[], preferredId?: string | null) => {
    if (list.length === 0) {
      setActiveWorkspaceIdState(null);
      return;
    }
    const storedId =
      typeof window !== "undefined" ? window.sessionStorage.getItem(ACTIVE_WORKSPACE_KEY) : null;
    const candidate = preferredId || storedId;
    const exists = candidate && list.some((ws) => ws.id === candidate);
    const chosen = exists ? candidate : list[0].id;
    setActiveWorkspaceIdState(chosen);
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem(ACTIVE_WORKSPACE_KEY, chosen);
    }
  }, []);

  const refreshSession = useCallback(async () => {
    setError(null);
    try {
      const data = await authApi.me();
      setUser(data.user);
      setWorkspaces(data.workspaces);
      selectWorkspace(data.workspaces);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setUser(null);
        setWorkspaces([]);
        setActiveWorkspaceIdState(null);
        const nextParam = encodeURIComponent(pathname || "/dashboard");
        router.replace(`/login?next=${nextParam}`);
        return;
      }
      setError(
        err instanceof Error
          ? err.message
          : "Unable to reach the FrameTest AI API to verify your session."
      );
    } finally {
      setIsLoading(false);
    }
  }, [pathname, router, selectWorkspace]);

  useEffect(() => {
    void refreshSession();
  }, [refreshSession]);

  const setActiveWorkspaceId = useCallback((workspaceId: string) => {
    setActiveWorkspaceIdState(workspaceId);
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem(ACTIVE_WORKSPACE_KEY, workspaceId);
    }
  }, []);

  const createWorkspace = useCallback(
    async (name: string) => {
      const created = await workspaceApi.create(name);
      const updated = [...workspaces, created];
      setWorkspaces(updated);
      selectWorkspace(updated, created.id);
      return created;
    },
    [selectWorkspace, workspaces]
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setUser(null);
      setWorkspaces([]);
      setActiveWorkspaceIdState(null);
      if (typeof window !== "undefined") {
        window.sessionStorage.removeItem(ACTIVE_WORKSPACE_KEY);
      }
      router.replace("/login");
    }
  }, [router]);

  const activeWorkspace = useMemo(
    () => workspaces.find((ws) => ws.id === activeWorkspaceId) || workspaces[0] || null,
    [activeWorkspaceId, workspaces]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      workspaces,
      activeWorkspace,
      isLoading,
      error,
      setActiveWorkspaceId,
      refreshSession,
      createWorkspace,
      logout,
    }),
    [
      activeWorkspace,
      createWorkspace,
      error,
      isLoading,
      logout,
      refreshSession,
      setActiveWorkspaceId,
      user,
      workspaces,
    ]
  );

  if (isLoading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background">
        <LogoMark />
        <p className="font-mono text-xs text-muted-foreground animate-pulse-soft">
          Verifying secure session...
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background px-6 text-center">
        <LogoMark />
        <div className="max-w-md rounded-2xl border border-border bg-card p-6 shadow-card">
          <h1 className="font-display text-lg font-semibold text-foreground">
            Unable to verify session
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">{error}</p>
          <button
            type="button"
            onClick={() => {
              setIsLoading(true);
              void refreshSession();
            }}
            className="mt-5 inline-flex h-10 items-center justify-center rounded-lg bg-primary px-5 text-sm font-medium text-primary-foreground hover:bg-primary/90"
          >
            Retry connection
          </button>
        </div>
      </div>
    );
  }

  if (!user) {
    return null;
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider>.");
  }
  return ctx;
}
