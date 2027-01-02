"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Check,
  CreditCard,
  ExternalLink,
  Loader2,
  Plus,
  ShieldCheck,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError } from "@/lib/api";
import { workspaceApi, type WorkspaceMemberRecord } from "@/lib/auth";
import { billingApi, type BillingSummaryResponse } from "@/lib/billing";

function usagePercent(used: number, limit: number | null): number {
  if (limit === null || limit <= 0) return 0;
  return Math.min(100, Math.round((used / limit) * 100));
}

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export default function SettingsPage() {
  const { activeWorkspace, refreshSession, createWorkspace } = useAuth();
  const [wsName, setWsName] = useState(activeWorkspace?.name || "");
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [newWsName, setNewWsName] = useState("");
  const [creatingWs, setCreatingWs] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const [members, setMembers] = useState<WorkspaceMemberRecord[]>([]);
  const [loadingMembers, setLoadingMembers] = useState(false);

  const [billing, setBilling] = useState<BillingSummaryResponse | null>(null);
  const [loadingBilling, setLoadingBilling] = useState(false);
  const [billingAction, setBillingAction] = useState<string | null>(null);
  const [billingError, setBillingError] = useState<string | null>(null);

  const canManage = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  useEffect(() => {
    setWsName(activeWorkspace?.name || "");
    setSaveMessage(null);
    setSaveError(null);
    setBillingError(null);
  }, [activeWorkspace?.id, activeWorkspace?.name]);

  const loadBilling = useCallback(async () => {
    if (!activeWorkspace?.id) return;
    setLoadingBilling(true);
    try {
      const data = await billingApi.summary(activeWorkspace.id);
      setBilling(data);
    } catch {
      setBilling(null);
    } finally {
      setLoadingBilling(false);
    }
  }, [activeWorkspace?.id]);

  useEffect(() => {
    if (!activeWorkspace?.id) return;
    let cancelled = false;
    setLoadingMembers(true);
    workspaceApi
      .listMembers(activeWorkspace.id)
      .then((list) => {
        if (!cancelled) setMembers(list);
      })
      .catch(() => {
        if (!cancelled) setMembers([]);
      })
      .finally(() => {
        if (!cancelled) setLoadingMembers(false);
      });
    void loadBilling();
    return () => {
      cancelled = true;
    };
  }, [activeWorkspace?.id, loadBilling]);

  async function handleRename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeWorkspace) return;
    setSaveError(null);
    setSaveMessage(null);
    setSaving(true);
    try {
      await workspaceApi.update(activeWorkspace.id, { name: wsName.trim() });
      await refreshSession();
      setSaveMessage("Workspace updated.");
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.message : "Could not update workspace.");
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateWorkspace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreateError(null);
    if (newWsName.trim().length < 2) {
      setCreateError("Workspace name must be at least 2 characters.");
      return;
    }
    setCreatingWs(true);
    try {
      await createWorkspace(newWsName.trim());
      setNewWsName("");
    } catch (err) {
      setCreateError(err instanceof ApiError ? err.message : "Could not create workspace.");
    } finally {
      setCreatingWs(false);
    }
  }

  async function handleCheckout(planCode: "starter" | "agency") {
    if (!activeWorkspace) return;
    setBillingError(null);
    setBillingAction(planCode);
    try {
      const res = await billingApi.createCheckout(activeWorkspace.id, planCode);
      window.location.href = res.checkout_url;
    } catch (err) {
      setBillingError(
        err instanceof ApiError ? err.message : "Unable to start Stripe Checkout session."
      );
      setBillingAction(null);
    }
  }

  async function handlePortal() {
    if (!activeWorkspace) return;
    setBillingError(null);
    setBillingAction("portal");
    try {
      const res = await billingApi.createPortal(activeWorkspace.id);
      window.location.href = res.portal_url;
    } catch (err) {
      setBillingError(
        err instanceof ApiError ? err.message : "Unable to open Stripe Billing Portal."
      );
      setBillingAction(null);
    }
  }

  const sub = billing?.subscription ?? null;
  const usage = billing?.usage ?? null;
  const planName =
    billing?.available_plans.find((p) => p.code === billing.current_plan)?.name ||
    (activeWorkspace?.plan === "agency" ? "Agency" : "Brand Starter");

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Settings"
        badge="Workspace & Billing"
        description="Manage your active tenant workspace, team roles, Stripe subscription billing, and live monthly plan usage."
      />

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <CardTitle>Active Workspace</CardTitle>
                {activeWorkspace?.role ? (
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {activeWorkspace.role}
                  </Badge>
                ) : null}
              </div>
              <CardDescription>
                {canManage
                  ? "Changes persist directly to PostgreSQL."
                  : "Read-only: only OWNER or ADMIN members can modify workspace settings."}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {saveError ? (
                <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900">
                  <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
                  {saveError}
                </div>
              ) : null}
              {saveMessage ? (
                <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                  <Check className="h-4 w-4 shrink-0" />
                  {saveMessage}
                </div>
              ) : null}

              <form onSubmit={handleRename} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="ws-name">Workspace name</Label>
                  <Input
                    id="ws-name"
                    value={wsName}
                    onChange={(e) => setWsName(e.target.value)}
                    disabled={!canManage || saving}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="ws-slug">Slug</Label>
                  <Input id="ws-slug" value={activeWorkspace?.slug || ""} disabled />
                </div>
                <Button type="submit" disabled={!canManage || saving}>
                  {saving ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Saving...
                    </>
                  ) : (
                    "Save changes"
                  )}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Workspace Members</CardTitle>
              <CardDescription>
                Live membership records loaded from{" "}
                <code className="font-mono text-xs">
                  GET /api/v1/workspaces/{`{id}`}/members
                </code>
                .
              </CardDescription>
            </CardHeader>
            <CardContent className="px-0 pb-2">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="pl-6">Member</TableHead>
                    <TableHead>Email</TableHead>
                    <TableHead className="pr-6 text-right">Role</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {loadingMembers ? (
                    <TableRow>
                      <TableCell
                        colSpan={3}
                        className="py-8 text-center text-sm text-muted-foreground"
                      >
                        Loading members...
                      </TableCell>
                    </TableRow>
                  ) : members.length > 0 ? (
                    members.map((m) => (
                      <TableRow key={m.id}>
                        <TableCell className="pl-6 font-medium text-foreground">
                          {m.user.full_name}
                        </TableCell>
                        <TableCell className="text-muted-foreground">{m.user.email}</TableCell>
                        <TableCell className="pr-6 text-right">
                          <Badge variant="outline" className="font-mono text-[10px]">
                            {m.role}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))
                  ) : (
                    <TableRow>
                      <TableCell
                        colSpan={3}
                        className="py-8 text-center text-sm text-muted-foreground"
                      >
                        No members loaded.
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-signal" />
                <CardTitle>Create Additional Workspace</CardTitle>
              </div>
              <CardDescription>
                Each workspace is an isolated tenant boundary with you assigned as OWNER.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {createError ? (
                <div className="mb-3 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900">
                  <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
                  {createError}
                </div>
              ) : null}
              <form onSubmit={handleCreateWorkspace} className="flex flex-col gap-3 sm:flex-row">
                <Input
                  placeholder="New brand workspace name"
                  value={newWsName}
                  onChange={(e) => setNewWsName(e.target.value)}
                  disabled={creatingWs}
                />
                <Button type="submit" disabled={creatingWs} className="shrink-0">
                  {creatingWs ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Plus className="h-4 w-4" />
                  )}
                  Create
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6 lg:col-span-5">
          <Card className="border-primary/25">
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <CreditCard className="h-4 w-4 text-signal" />
                  <Badge variant="accent">Billing &amp; Plan</Badge>
                </div>
                <Badge
                  variant={sub?.status === "active" ? "success" : "outline"}
                  className="font-mono text-[10px]"
                >
                  {sub ? sub.status : "no_stripe_sub"}
                </Badge>
              </div>
              <CardTitle className="text-xl">{planName}</CardTitle>
              <CardDescription>
                Live subscription state and usage synchronized via Stripe webhooks.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {loadingBilling ? (
                <div className="flex items-center gap-2 py-4 text-sm text-muted-foreground">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Loading billing state...
                </div>
              ) : null}

              {billing?.entitlement_notice ? (
                <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{billing.entitlement_notice}</span>
                </div>
              ) : null}

              {billing && !billing.stripe_configured ? (
                <div className="flex items-start gap-2 rounded-lg border border-border bg-secondary/40 px-3 py-2 text-xs text-muted-foreground">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>
                    Stripe credentials are not yet configured on this backend. Entitlement limits
                    continue to be enforced from the database billing catalog.
                  </span>
                </div>
              ) : null}

              {billingError ? (
                <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900">
                  <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
                  {billingError}
                </div>
              ) : null}

              {sub ? (
                <div className="grid grid-cols-2 gap-3 rounded-lg border bg-secondary/30 p-3 text-xs">
                  <div>
                    <p className="text-muted-foreground">Billing Period</p>
                    <p className="mt-0.5 font-mono text-foreground">
                      {formatDate(sub.current_period_start)} – {formatDate(sub.current_period_end)}
                    </p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Renewal</p>
                    <p className="mt-0.5 font-mono text-foreground">
                      {sub.cancel_at_period_end
                        ? `Cancels ${formatDate(sub.current_period_end)}`
                        : formatDate(sub.current_period_end)}
                    </p>
                  </div>
                </div>
              ) : null}

              {usage ? (
                <div className="space-y-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Usage ({usage.billing_period_month})
                  </p>
                  {[
                    { label: "Brands", used: usage.brands_used, limit: usage.brands_limit },
                    {
                      label: "Creative briefs (mo)",
                      used: usage.briefs_used,
                      limit: usage.briefs_limit,
                    },
                    {
                      label: "Approval queues",
                      used: usage.approval_queues_used,
                      limit: usage.approval_queues_limit,
                    },
                    {
                      label: "Captioned MP4 exports (mo)",
                      used: usage.exports_used,
                      limit: usage.exports_limit,
                    },
                  ].map((row) => (
                    <div key={row.label} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="text-muted-foreground">{row.label}</span>
                        <span className="font-mono text-foreground">
                          {row.used} / {row.limit === null ? "Unlimited" : row.limit}
                        </span>
                      </div>
                      {row.limit !== null ? (
                        <Progress value={usagePercent(row.used, row.limit)} />
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : null}

              <Separator />

              {canManage ? (
                <div className="space-y-2">
                  {billing?.has_billing_customer ? (
                    <Button
                      variant="outline"
                      className="w-full"
                      disabled={!billing.stripe_configured || billingAction !== null}
                      onClick={() => void handlePortal()}
                    >
                      {billingAction === "portal" ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <ExternalLink className="h-4 w-4" />
                      )}
                      Manage subscription (Stripe Portal)
                    </Button>
                  ) : null}

                  {!sub || !["active", "trialing", "past_due"].includes(sub.status) ? (
                    <div className="grid gap-2 sm:grid-cols-2">
                      <Button
                        variant={billing?.current_plan === "starter" ? "outline" : "default"}
                        disabled={
                          !billing?.stripe_configured ||
                          !billing?.starter_price_configured ||
                          billingAction !== null
                        }
                        onClick={() => void handleCheckout("starter")}
                      >
                        {billingAction === "starter" ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : null}
                        Subscribe Starter
                      </Button>
                      <Button
                        disabled={
                          !billing?.stripe_configured ||
                          !billing?.agency_price_configured ||
                          billingAction !== null
                        }
                        onClick={() => void handleCheckout("agency")}
                      >
                        {billingAction === "agency" ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : null}
                        Upgrade to Agency
                      </Button>
                    </div>
                  ) : (
                    <p className="text-center text-xs text-muted-foreground">
                      Use the Stripe Portal above to change plans, update cards, or cancel.
                    </p>
                  )}
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">
                  Only workspace OWNER or ADMIN roles can manage subscriptions.
                </p>
              )}

              <Button variant="ghost" className="w-full" asChild>
                <a href="/brands">Manage workspace brands</a>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
