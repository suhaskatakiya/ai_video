"use client";

import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Check, Loader2, Plus, ShieldCheck } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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

  const canEditWorkspace =
    activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  useEffect(() => {
    setWsName(activeWorkspace?.name || "");
    setSaveMessage(null);
    setSaveError(null);
  }, [activeWorkspace?.id, activeWorkspace?.name]);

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
    return () => {
      cancelled = true;
    };
  }, [activeWorkspace?.id]);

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

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Settings"
        badge="Phase 2 Active"
        description="Manage your active tenant workspace, inspect members and RBAC roles, and review plan specifications."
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
                {canEditWorkspace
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
                    disabled={!canEditWorkspace || saving}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="ws-slug">Slug</Label>
                  <Input id="ws-slug" value={activeWorkspace?.slug || ""} disabled />
                </div>
                <Button type="submit" disabled={!canEditWorkspace || saving}>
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

          {/* Members Table */}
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
                      <TableCell colSpan={3} className="py-8 text-center text-sm text-muted-foreground">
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
                      <TableCell colSpan={3} className="py-8 text-center text-sm text-muted-foreground">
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

        <div className="lg:col-span-5">
          <Card className="border-primary/25">
            <CardHeader>
              <div className="flex items-center justify-between">
                <Badge variant="accent">Initial Offer Spec</Badge>
                <span className="font-mono text-xs text-muted-foreground">
                  {activeWorkspace?.plan || "starter"}
                </span>
              </div>
              <CardTitle className="text-xl">Brand Starter Plan</CardTitle>
              <CardDescription>
                Commercial offer encoded into the backend billing module (`/api/v1/billing/plans`).
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <ul className="space-y-2.5 text-sm text-foreground">
                {[
                  "1 brand per subscription",
                  "12 captioned video exports per month",
                  "3 product creative briefs per month",
                  "Multiple opening hooks per product demo",
                  "1 dedicated approval queue",
                ].map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-signal" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <Separator />
              <div className="space-y-1">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Future Agency Plan
                </p>
                <p className="text-sm text-muted-foreground">
                  Architected to support <strong>5 separate approval queues</strong> with isolated
                  review permissions.
                </p>
              </div>
              <Button variant="outline" className="w-full" asChild>
                <a href="/brands">Manage workspace brands</a>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
