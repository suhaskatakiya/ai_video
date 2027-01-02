"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowUpRight, LogOut, Menu, X } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { LogoMark } from "@/components/brand/LogoMark";
import { ApiStatusBadge } from "@/components/layout/ApiStatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { APP_NAV_ITEMS, APP_SECONDARY_NAV_ITEMS } from "@/lib/navigation";
import { cn } from "@/lib/utils";

interface AppShellProps {
  children: ReactNode;
}

function SidebarContent({ pathname, onNavigate }: { pathname: string; onNavigate?: () => void }) {
  const { user, workspaces, activeWorkspace, setActiveWorkspaceId, logout } = useAuth();
  const [loggingOut, setLoggingOut] = useState(false);

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await logout();
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center px-5">
        <Link href="/" onClick={onNavigate} className="focus-visible:outline-none">
          <LogoMark />
        </Link>
      </div>
      <Separator />

      <div className="px-3 py-4">
        <div className="mb-2 flex items-center justify-between px-2.5">
          <span className="font-mono text-[10px] font-medium uppercase tracking-widest text-muted-foreground">
            Workspace
          </span>
          {activeWorkspace?.role ? (
            <Badge variant="outline" className="px-1.5 py-0 font-mono text-[9px]">
              {activeWorkspace.role}
            </Badge>
          ) : null}
        </div>
        {workspaces.length > 1 ? (
          <select
            aria-label="Select active workspace"
            value={activeWorkspace?.id || ""}
            onChange={(e) => setActiveWorkspaceId(e.target.value)}
            className="w-full rounded-xl border border-border bg-secondary/50 px-3 py-2.5 text-sm font-medium text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
          >
            {workspaces.map((ws) => (
              <option key={ws.id} value={ws.id}>
                {ws.name}
              </option>
            ))}
          </select>
        ) : (
          <div className="rounded-xl border border-border bg-secondary/50 px-3 py-2.5">
            <div className="truncate text-sm font-medium text-foreground">
              {activeWorkspace?.name || "Workspace"}
            </div>
            <p className="mt-0.5 truncate font-mono text-[11px] text-muted-foreground">
              {activeWorkspace?.slug || "active"} · {activeWorkspace?.plan || "starter"}
            </p>
          </div>
        )}
      </div>

      <nav className="flex-1 space-y-1 px-3 py-2" aria-label="Workspace navigation">
        {APP_NAV_ITEMS.map((item) => {
          const isActive = pathname === item.href || pathname.startsWith(`${item.href}/`);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={cn(
                "group flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                isActive
                  ? "bg-primary text-primary-foreground shadow-sm"
                  : "text-muted-foreground hover:bg-secondary hover:text-foreground"
              )}
            >
              <span className="flex items-center gap-2.5">
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </span>
              {item.phase && !isActive ? (
                <span className="font-mono text-[10px] text-muted-foreground/75">
                  {item.phase.replace("Phase ", "P")}
                </span>
              ) : null}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto px-3 pb-4">
        <Separator className="mb-3" />
        <nav className="space-y-1" aria-label="Secondary navigation">
          {APP_SECONDARY_NAV_ITEMS.map((item) => {
            const isActive = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onNavigate}
                className={cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                )}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="mt-4 rounded-xl border border-border bg-card p-3.5">
          <div className="truncate text-xs font-semibold text-foreground">{user?.full_name}</div>
          <div className="truncate text-[11px] text-muted-foreground">{user?.email}</div>
          <Button
            variant="outline"
            size="sm"
            className="mt-3 w-full"
            onClick={handleLogout}
            disabled={loggingOut}
          >
            <LogOut className="h-3.5 w-3.5" />
            {loggingOut ? "Signing out..." : "Sign out"}
          </Button>
        </div>
      </div>
    </div>
  );
}

export function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();
  const { activeWorkspace } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-background">
      {/* Desktop Sidebar */}
      <aside className="hidden w-[264px] shrink-0 border-r border-border bg-card lg:fixed lg:inset-y-0 lg:flex lg:flex-col">
        <SidebarContent pathname={pathname} />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <button
            type="button"
            aria-label="Close navigation menu"
            className="fixed inset-0 bg-black/40 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-[272px] max-w-[85vw] flex-col bg-card shadow-elevated">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close menu"
              className="absolute right-3 top-4 rounded-md p-1.5 text-muted-foreground hover:bg-secondary hover:text-foreground"
            >
              <X className="h-5 w-5" />
            </button>
            <SidebarContent pathname={pathname} onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      ) : null}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col lg:pl-[264px]">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border bg-background/90 px-4 backdrop-blur-md sm:px-8">
          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              size="icon"
              className="lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </Button>
            <span className="hidden font-mono text-xs text-muted-foreground sm:inline">
              FrameTest AI Studio · {activeWorkspace?.plan === "agency" ? "Agency" : "Starter"}
            </span>
          </div>

          <div className="flex items-center gap-3">
            <ApiStatusBadge />
            <Button variant="outline" size="sm" asChild className="hidden sm:inline-flex">
              <Link href="/">
                Marketing Site
                <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1240px] flex-1 px-4 py-8 sm:px-8 sm:py-10">
          {children}
        </main>
      </div>
    </div>
  );
}
