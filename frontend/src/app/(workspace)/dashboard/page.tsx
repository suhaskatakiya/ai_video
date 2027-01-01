"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, CheckSquare, Film, FolderKanban, Package, ShieldCheck } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { ApiStatusBadge } from "@/components/layout/ApiStatusBadge";
import { PageHeader } from "@/components/layout/PageHeader";
import { OnboardingChecklist } from "@/components/pilot/OnboardingChecklist";
import { PilotFeedbackCard } from "@/components/pilot/PilotFeedbackCard";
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
import { aiApi, type BriefQuotaResponse } from "@/lib/ai";
import { type BackendHealthPayload } from "@/lib/api";
import {
  formatDurationCompact,
  pilotApi,
  type OnboardingProgressResponse,
  type PilotMetricsResponse,
} from "@/lib/pilot";
import {
  exportsApi,
  rendersApi,
  type ExportStatsResponse,
  type RenderJobRecord,
} from "@/lib/renders";

const INTEGRATION_LABELS: Record<string, string> = {
  database: "PostgreSQL Database",
  auth_jwt: "JWT Authentication",
  gemini_ai: "Google Gemini API",
  object_storage_s3: "S3-Compatible Storage",
  video_engine: "Remotion + FFmpeg Engine",
  billing_stripe: "Stripe Billing",
};

function statusVariant(value: string): "success" | "warning" | "outline" {
  if (value === "configured" || value === "connected" || value === "ready") return "success";
  if (
    value === "not_configured" ||
    value === "unreachable" ||
    value === "misconfigured" ||
    value === "binaries_missing"
  ) {
    return "warning";
  }
  return "outline";
}

function formatStatusLabel(value: string): string {
  if (value === "ready") return "Ready";
  if (value === "binaries_missing") return "Binaries missing";
  if (value === "connected") return "Connected";
  if (value === "unreachable") return "Unreachable";
  if (value === "misconfigured") return "Misconfigured";
  if (value === "configured") return "Configured";
  if (value === "not_configured") return "Not configured";
  return value.replaceAll("_", " ");
}

export default function DashboardPage() {
  const { user, activeWorkspace, workspaces } = useAuth();
  const [health, setHealth] = useState<BackendHealthPayload | null>(null);
  const [exportStats, setExportStats] = useState<ExportStatsResponse | null>(null);
  const [briefQuota, setBriefQuota] = useState<BriefQuotaResponse | null>(null);
  const [recentRenders, setRecentRenders] = useState<RenderJobRecord[]>([]);
  const [onboarding, setOnboarding] = useState<OnboardingProgressResponse | null>(null);
  const [pilotMetrics, setPilotMetrics] = useState<PilotMetricsResponse | null>(null);

  const handleStatusLoaded = useCallback((payload: BackendHealthPayload | null) => {
    setHealth(payload);
  }, []);

  useEffect(() => {
    if (!activeWorkspace) return;
    let cancelled = false;
    Promise.all([
      exportsApi.stats(activeWorkspace.id).catch(() => null),
      aiApi.quota(activeWorkspace.id).catch(() => null),
      rendersApi.list(activeWorkspace.id).catch(() => []),
      pilotApi.onboarding(activeWorkspace.id).catch(() => null),
      pilotApi.metrics(activeWorkspace.id).catch(() => null),
    ]).then(([stats, bQuota, renders, onb, pMetrics]) => {
      if (cancelled) return;
      setExportStats(stats);
      setBriefQuota(bQuota);
      setRecentRenders(renders.slice(0, 5));
      setOnboarding(onb);
      setPilotMetrics(pMetrics);
    });
    return () => {
      cancelled = true;
    };
  }, [activeWorkspace]);

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title={`Welcome, ${user?.full_name.split(" ")[0] || "there"}`}
        badge={activeWorkspace ? `${activeWorkspace.name} · ${activeWorkspace.role}` : "Active"}
        description="Live workspace metrics, export quota ledger, and Remotion rendering readiness."
        actions={
          <Button variant="outline" asChild>
            <Link href="/library">
              Open library
              <ArrowRight className="h-4 w-4" />
            </Link>
          </Button>
        }
      />

      {/* Real-Backend Founder Onboarding Guide */}
      {onboarding ? <OnboardingChecklist data={onboarding} /> : null}

      {/* Live Stats Cards */}
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader className="pb-3">
            <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
              Exports This Month
            </CardDescription>
            <CardTitle className="font-mono text-3xl font-semibold">
              {exportStats ? exportStats.exports_this_month : "—"}
              {exportStats && exportStats.monthly_limit !== null ? (
                <span className="text-base font-normal text-muted-foreground">
                  {" "}
                  / {exportStats.monthly_limit}
                </span>
              ) : null}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {exportStats && exportStats.monthly_limit !== null ? (
              <Progress
                value={exportStats.exports_this_month}
                max={exportStats.monthly_limit}
              />
            ) : null}
            <p className="text-xs text-muted-foreground">
              {exportStats && exportStats.remaining_quota !== null
                ? `${exportStats.remaining_quota} remaining (${exportStats.billing_period_month})`
                : `${exportStats?.total_exports ?? 0} total completed exports`}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
              Total Completed Exports
            </CardDescription>
            <CardTitle className="font-mono text-3xl font-semibold">
              {exportStats ? exportStats.total_exports : "—"}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              {exportStats
                ? `${exportStats.queued_jobs} queued · ${exportStats.processing_jobs} rendering · ${exportStats.failed_jobs} failed`
                : "Loading render queue..."}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
              Creative Briefs
            </CardDescription>
            <CardTitle className="font-mono text-3xl font-semibold">
              {briefQuota ? briefQuota.used : "—"}
              {briefQuota && briefQuota.limit !== null ? (
                <span className="text-base font-normal text-muted-foreground">
                  {" "}
                  / {briefQuota.limit}
                </span>
              ) : null}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {briefQuota && briefQuota.limit !== null ? (
              <Progress value={briefQuota.used} max={briefQuota.limit} />
            ) : null}
            <p className="text-xs text-muted-foreground">
              {briefQuota ? `${briefQuota.billing_period_month} UTC` : "Loading brief quota..."}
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
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Isolated tenant boundaries backed by PostgreSQL
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Recent Render Activity */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-2">
          <div>
            <CardTitle>Recent Render Activity</CardTitle>
            <CardDescription>Latest Remotion MP4 render jobs in this workspace.</CardDescription>
          </div>
          <Button variant="outline" size="sm" asChild>
            <Link href="/library">View all exports</Link>
          </Button>
        </CardHeader>
        <CardContent className="px-0 pb-2">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-6">Brief / Product</TableHead>
                <TableHead>Ratio</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="pr-6 text-right">Progress</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {recentRenders.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4} className="py-8 text-center text-sm text-muted-foreground">
                    No render jobs yet. Approve a variation in Approvals to start rendering.
                  </TableCell>
                </TableRow>
              ) : (
                recentRenders.map((job) => (
                  <TableRow key={job.id}>
                    <TableCell className="pl-6">
                      <div className="font-medium text-foreground">
                        {job.brief_title || "Render job"}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        {job.brand_name} · {job.product_name}
                      </div>
                    </TableCell>
                    <TableCell className="font-mono text-xs">{job.aspect_ratio}</TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          job.status === "completed"
                            ? "success"
                            : job.status === "failed"
                              ? "warning"
                              : "outline"
                        }
                        className="font-mono text-[10px]"
                      >
                        {job.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="pr-6 text-right font-mono text-xs">
                      {job.progress}%
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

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
                      {value === "configured" || value === "connected" || value === "ready"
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

      {/* Quick navigation */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {[
          {
            title: "Products",
            href: "/products",
            icon: Package,
            desc: "Catalog records and verified feature facts.",
          },
          {
            title: "Creative Projects",
            href: "/projects",
            icon: FolderKanban,
            desc: "Monthly briefs and opening hook variations.",
          },
          {
            title: "Approvals",
            href: "/approvals",
            icon: CheckSquare,
            desc: "Review queues, checklist, and render launch.",
          },
          {
            title: "Video Library",
            href: "/library",
            icon: Film,
            desc: "Original product demos and exported MP4s.",
          },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Link key={item.href} href={item.href} className="group">
              <Card className="h-full transition-all duration-150 hover:border-foreground/25 hover:shadow-elevated">
                <CardHeader className="pb-2">
                  <Icon className="mb-2 h-5 w-5 text-signal" />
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

      {/* Real Pilot Activation Metrics */}
      {pilotMetrics ? (
        <Card>
          <CardHeader>
            <CardTitle>Workspace Activation Milestones</CardTitle>
            <CardDescription>
              Computed directly from real PostgreSQL timestamps — no fabricated benchmarks.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <p className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                Time to 1st Generation
              </p>
              <p className="mt-1 font-mono text-xl font-semibold text-foreground">
                {formatDurationCompact(pilotMetrics.time_to_first_generation_seconds)}
              </p>
            </div>
            <div>
              <p className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                Time to 1st Approval
              </p>
              <p className="mt-1 font-mono text-xl font-semibold text-foreground">
                {formatDurationCompact(pilotMetrics.time_to_first_approval_seconds)}
              </p>
            </div>
            <div>
              <p className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                Time to 1st Export
              </p>
              <p className="mt-1 font-mono text-xl font-semibold text-foreground">
                {formatDurationCompact(pilotMetrics.time_to_first_export_seconds)}
              </p>
            </div>
            <div>
              <p className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                Active Days (30d)
              </p>
              <p className="mt-1 font-mono text-xl font-semibold text-foreground">
                {pilotMetrics.distinct_active_days_30d}
              </p>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {activeWorkspace ? <PilotFeedbackCard workspaceId={activeWorkspace.id} /> : null}

      <div className="flex items-start gap-3 rounded-2xl border border-border bg-secondary/40 p-5">
        <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-signal" />
        <div className="space-y-1">
          <p className="text-sm font-medium text-foreground">Authenticity-first video pipeline</p>
          <p className="text-sm leading-relaxed text-muted-foreground">
            Every exported MP4 layers approved hooks, captions, and CTAs over your immutable,
            checksum-verified original product demonstration footage.
          </p>
        </div>
      </div>
    </div>
  );
}
