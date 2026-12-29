"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { ArrowRight, CheckSquare, Film, FolderKanban, Package, ShieldCheck } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { ApiStatusBadge } from "@/components/layout/ApiStatusBadge";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { COMMERCIAL_OFFER, type BackendHealthPayload } from "@/lib/api";

const INTEGRATION_LABELS: Record<string, string> = {
  database: "PostgreSQL Database",
  auth_jwt: "JWT Authentication",
  gemini_ai: "Google Gemini API",
  object_storage_s3: "S3-Compatible Storage",
  video_engine: "Remotion + FFmpeg Engine",
  billing_stripe: "Stripe Billing",
};

function statusVariant(value: string): "success" | "warning" | "outline" {
  if (value === "configured" || value === "connected") return "success";
  if (value === "not_configured" || value === "unreachable" || value === "misconfigured") {
    return "warning";
  }
  return "outline";
}

function formatStatusLabel(value: string): string {
  if (value === "connected") return "Connected";
  if (value === "unreachable") return "Unreachable";
  if (value === "misconfigured") return "Misconfigured";
  if (value === "configured") return "Configured";
  if (value === "not_configured") return "Not configured";
  if (value === "planned_phase_6") return "Planned · Phase 6";
  return value.replaceAll("_", " ");
}

export default function DashboardPage() {
  const { user, activeWorkspace, workspaces } = useAuth();
  const [health, setHealth] = useState<BackendHealthPayload | null>(null);

  const handleStatusLoaded = useCallback((payload: BackendHealthPayload | null) => {
    setHealth(payload);
  }, []);

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title={`Welcome, ${user?.full_name.split(" ")[0] || "there"}`}
        badge={activeWorkspace ? `${activeWorkspace.name} · ${activeWorkspace.role}` : "Active"}
        description="Authenticated tenant workspace connected to PostgreSQL. Media uploads, AI copywriting, approvals, and rendering activate in Phases 3–6."
        actions={
          <Button variant="outline" asChild>
            <Link href="/settings">
              Manage workspace
              <ArrowRight className="h-4 w-4" />
            </Link>
          </Button>
        }
      />

      {/* Plan Allowance Cards (0 used — honest empty state) */}
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader className="pb-3">
            <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
              Monthly Exports
            </CardDescription>
            <CardTitle className="font-mono text-3xl font-semibold">
              0{" "}
              <span className="text-base font-normal text-muted-foreground">
                / {COMMERCIAL_OFFER.starter.monthlyExports}
              </span>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            <Progress value={0} max={COMMERCIAL_OFFER.starter.monthlyExports} />
            <p className="text-xs text-muted-foreground">Captioned MP4 exports (Phase 6)</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
              Creative Briefs
            </CardDescription>
            <CardTitle className="font-mono text-3xl font-semibold">
              0{" "}
              <span className="text-base font-normal text-muted-foreground">
                / {COMMERCIAL_OFFER.starter.monthlyBriefs}
              </span>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            <Progress value={0} max={COMMERCIAL_OFFER.starter.monthlyBriefs} />
            <p className="text-xs text-muted-foreground">
              Product creative briefs / month (Phase 4)
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
              Your Workspaces
            </CardDescription>
            <CardTitle className="font-mono text-3xl font-semibold">{workspaces.length}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            <p className="text-xs text-muted-foreground">
              Isolated tenant boundaries backed by PostgreSQL
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
              Approval Queues
            </CardDescription>
            <CardTitle className="font-mono text-3xl font-semibold">
              {COMMERCIAL_OFFER.starter.approvalQueues}{" "}
              <span className="text-base font-normal text-muted-foreground">Starter spec</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            <p className="text-xs leading-relaxed text-muted-foreground">
              Future Agency plan unlocks{" "}
              <strong className="font-medium text-foreground">
                {COMMERCIAL_OFFER.agency.approvalQueues} separate queues
              </strong>
              .
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Live Backend Readiness Table */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>System &amp; Integration Readiness</CardTitle>
            <CardDescription className="mt-1">
              Live status reported by <code className="font-mono text-xs">GET /api/v1/health</code>.
            </CardDescription>
          </div>
          <ApiStatusBadge onStatusLoaded={handleStatusLoaded} />
        </CardHeader>
        <CardContent className="px-0 pb-2">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-6">Component</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="pr-6 text-right">Notes</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {health ? (
                Object.entries(health.integrations).map(([key, value]) => (
                  <TableRow key={key}>
                    <TableCell className="pl-6 font-medium text-foreground">
                      {INTEGRATION_LABELS[key] || key}
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(value)} className="font-mono text-[11px]">
                        {formatStatusLabel(value)}
                      </Badge>
                    </TableCell>
                    <TableCell className="pr-6 text-right text-xs text-muted-foreground">
                      {value === "configured" || value === "connected"
                        ? "Live and ready"
                        : "Awaiting credentials or upcoming phase"}
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell
                    colSpan={3}
                    className="px-6 py-10 text-center text-sm text-muted-foreground"
                  >
                    Connecting to FastAPI health check...
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Quick navigation cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {[
          {
            title: "Products",
            href: "/products",
            icon: Package,
            desc: "Catalog records and verified feature facts.",
            phase: "Phase 3",
          },
          {
            title: "Creative Projects",
            href: "/projects",
            icon: FolderKanban,
            desc: "Monthly briefs and opening hook matrices.",
            phase: "Phase 4",
          },
          {
            title: "Video Library",
            href: "/library",
            icon: Film,
            desc: "Original product demos and exported MP4s.",
            phase: "Phase 3",
          },
          {
            title: "Approvals",
            href: "/approvals",
            icon: CheckSquare,
            desc: "Brand sign-off queue and claim checks.",
            phase: "Phase 5",
          },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Link key={item.href} href={item.href} className="group">
              <Card className="h-full transition-all duration-150 hover:border-foreground/25 hover:shadow-elevated">
                <CardHeader className="pb-2">
                  <div className="mb-2 flex items-center justify-between">
                    <Icon className="h-5 w-5 text-signal" />
                    <span className="font-mono text-[10px] text-muted-foreground">{item.phase}</span>
                  </div>
                  <CardTitle className="flex items-center justify-between text-base">
                    {item.title}
                    <ArrowRight className="h-4 w-4 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground">{item.desc}</p>
                </CardContent>
              </Card>
            </Link>
          );
        })}
      </div>

      {/* Authenticity Reminder */}
      <div className="flex items-start gap-3 rounded-2xl border border-border bg-secondary/40 p-5">
        <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-signal" />
        <div className="space-y-1">
          <p className="text-sm font-medium text-foreground">Authenticity-first architecture</p>
          <p className="text-sm leading-relaxed text-muted-foreground">
            Every future render preserves your uploaded product demonstration footage verbatim and
            restricts AI-generated hooks, captions, and CTAs strictly to verified product facts.
          </p>
        </div>
      </div>
    </div>
  );
}
