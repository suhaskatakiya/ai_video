"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  Check,
  CheckCircle2,
  CheckSquare,
  Clock,
  Loader2,
  MessageSquare,
  Plus,
  RefreshCw,
  ShieldAlert,
  Trash2,
  X,
  XCircle,
} from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { ApiError } from "@/lib/api";
import { assetsApi, type MediaAssetRecord } from "@/lib/assets";
import {
  approvalsApi,
  AUTHENTICITY_CHECKLIST_ITEMS,
  INITIAL_CHECKLIST,
  type ApprovalItemDetailRecord,
  type ApprovalItemRecord,
  type ApprovalQueueListResponse,
  type ApprovalState,
  type AuthenticityChecklist,
} from "@/lib/approvals";
import {
  ASPECT_RATIO_OPTIONS,
  rendersApi,
  type AspectRatio,
  type RenderQuotaResponse,
} from "@/lib/renders";

const textareaClass =
  "flex min-h-[78px] w-full rounded-lg border border-input bg-card px-3.5 py-2 text-sm text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50";

function stateBadge(state: ApprovalState): {
  label: string;
  variant: "success" | "warning" | "outline" | "accent" | "secondary";
} {
  switch (state) {
    case "approved":
      return { label: "Approved", variant: "success" };
    case "changes_requested":
      return { label: "Changes requested", variant: "warning" };
    case "rejected":
      return { label: "Rejected", variant: "outline" };
    default:
      return { label: "Pending review", variant: "accent" };
  }
}

export default function ApprovalsPage() {
  const { activeWorkspace } = useAuth();
  const [queueData, setQueueData] = useState<ApprovalQueueListResponse | null>(null);
  const [selectedQueueId, setSelectedQueueId] = useState<string | null>(null);
  const [stateFilter, setStateFilter] = useState<ApprovalState | "">("");
  const [items, setItems] = useState<ApprovalItemRecord[]>([]);
  const [selectedItemId, setSelectedItemId] = useState<string | null>(null);
  const [itemDetail, setItemDetail] = useState<ApprovalItemDetailRecord | null>(null);

  const [loading, setLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [acting, setActing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [showNewQueue, setShowNewQueue] = useState(false);
  const [newQueueName, setNewQueueName] = useState("");
  const [newQueueDesc, setNewQueueDesc] = useState("");

  const [checklist, setChecklist] = useState<AuthenticityChecklist>(INITIAL_CHECKLIST);
  const [overrideBlocked, setOverrideBlocked] = useState(false);
  const [overrideReason, setOverrideReason] = useState("");
  const [decisionNote, setDecisionNote] = useState("");
  const [decisionTimestamp, setDecisionTimestamp] = useState("");
  const [commentBody, setCommentBody] = useState("");
  const [commentTimestamp, setCommentTimestamp] = useState("");

  const [demoVideos, setDemoVideos] = useState<MediaAssetRecord[]>([]);
  const [renderQuota, setRenderQuota] = useState<RenderQuotaResponse | null>(null);
  const [renderSourceId, setRenderSourceId] = useState("");
  const [renderRatio, setRenderRatio] = useState<AspectRatio>("9:16");
  const [queueingRender, setQueueingRender] = useState(false);

  const canManageQueues =
    activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";
  const canReview = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";
  const canContribute =
    activeWorkspace?.role === "OWNER" ||
    activeWorkspace?.role === "ADMIN" ||
    activeWorkspace?.role === "EDITOR";

  const loadQueues = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const data = await approvalsApi.listQueues(activeWorkspace.id);
      setQueueData(data);
      if (data.items.length > 0) {
        setSelectedQueueId((prev) =>
          prev && data.items.some((q) => q.id === prev) ? prev : data.items[0].id
        );
      } else {
        setSelectedQueueId(null);
        setItems([]);
        setSelectedItemId(null);
        setItemDetail(null);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load approval queues.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  const loadItems = useCallback(async () => {
    if (!activeWorkspace || !selectedQueueId) return;
    try {
      const list = await approvalsApi.listQueueItems(
        activeWorkspace.id,
        selectedQueueId,
        stateFilter
      );
      setItems(list);
      if (list.length > 0) {
        setSelectedItemId((prev) =>
          prev && list.some((i) => i.id === prev) ? prev : list[0].id
        );
      } else {
        setSelectedItemId(null);
        setItemDetail(null);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load queue items.");
    }
  }, [activeWorkspace, selectedQueueId, stateFilter]);

  const loadItemDetail = useCallback(async () => {
    if (!activeWorkspace || !selectedItemId) {
      setItemDetail(null);
      return;
    }
    setLoadingDetail(true);
    try {
      const detail = await approvalsApi.getItemDetail(activeWorkspace.id, selectedItemId);
      setItemDetail(detail);
      setChecklist(INITIAL_CHECKLIST);
      setOverrideBlocked(false);
      setOverrideReason("");
      setDecisionNote("");
      setDecisionTimestamp("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load approval item.");
    } finally {
      setLoadingDetail(false);
    }
  }, [activeWorkspace, selectedItemId]);

  useEffect(() => {
    void loadQueues();
  }, [loadQueues]);

  useEffect(() => {
    void loadItems();
  }, [loadItems]);

  useEffect(() => {
    void loadItemDetail();
  }, [loadItemDetail]);

  useEffect(() => {
    if (!activeWorkspace) return;
    Promise.all([
      assetsApi
        .list(activeWorkspace.id, {
          media_type: "product_demo_video",
          upload_status: "uploaded",
        })
        .catch(() => []),
      rendersApi.quota(activeWorkspace.id).catch(() => null),
    ]).then(([vids, q]) => {
      setDemoVideos(vids);
      setRenderQuota(q);
      if (vids.length > 0 && !renderSourceId) {
        setRenderSourceId(vids[0].id);
      }
    });
  }, [activeWorkspace, renderSourceId]);

  async function handleStartRender() {
    if (!activeWorkspace || !itemDetail || !itemDetail.variation) return;
    if (!renderSourceId) {
      setError("Upload a source product demo video in Library first.");
      return;
    }
    setError(null);
    setNotice(null);
    setQueueingRender(true);
    try {
      const job = await rendersApi.create(activeWorkspace.id, {
        approval_item_id: itemDetail.id,
        variation_id: itemDetail.variation.id,
        source_media_id: renderSourceId,
        aspect_ratio: renderRatio,
      });
      setNotice(
        `Queued ${job.aspect_ratio} MP4 render job (${job.id.slice(0, 8)}…). Track progress in Library.`
      );
      const q = await rendersApi.quota(activeWorkspace.id).catch(() => null);
      if (q) setRenderQuota(q);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start render job.");
    } finally {
      setQueueingRender(false);
    }
  }

  const atQueueLimit =
    queueData !== null && queueData.quota.used >= queueData.quota.limit;

  async function handleCreateQueue(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeWorkspace) return;
    setError(null);
    setNotice(null);
    setActing(true);
    try {
      const created = await approvalsApi.createQueue(activeWorkspace.id, {
        name: newQueueName.trim(),
        description: newQueueDesc.trim() || null,
      });
      setShowNewQueue(false);
      setNewQueueName("");
      setNewQueueDesc("");
      setNotice(`Created approval queue "${created.name}".`);
      await loadQueues();
      setSelectedQueueId(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create queue.");
    } finally {
      setActing(false);
    }
  }

  async function handleDeleteQueue(queueId: string, name: string) {
    if (!activeWorkspace) return;
    setError(null);
    setNotice(null);
    setActing(true);
    try {
      await approvalsApi.deleteQueue(activeWorkspace.id, queueId);
      setNotice(`Deleted approval queue "${name}".`);
      await loadQueues();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete queue.");
    } finally {
      setActing(false);
    }
  }

  async function handleApprove() {
    if (!activeWorkspace || !itemDetail) return;
    setError(null);
    setNotice(null);
    setActing(true);
    try {
      const updated = await approvalsApi.approve(activeWorkspace.id, itemDetail.id, {
        checklist,
        comment: decisionNote.trim() || null,
        override_blocked: overrideBlocked,
        override_reason: overrideBlocked ? overrideReason.trim() : null,
      });
      setItemDetail(updated);
      setNotice(
        updated.override_used
          ? "Variation approved with documented override."
          : "Variation approved."
      );
      await loadQueues();
      await loadItems();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not approve item.");
    } finally {
      setActing(false);
    }
  }

  async function handleRequestChanges() {
    if (!activeWorkspace || !itemDetail) return;
    setError(null);
    setNotice(null);
    if (decisionNote.trim().length < 3) {
      setError("Please enter feedback explaining the requested changes.");
      return;
    }
    setActing(true);
    try {
      const ts = decisionTimestamp.trim() ? Number(decisionTimestamp) : null;
      const updated = await approvalsApi.requestChanges(activeWorkspace.id, itemDetail.id, {
        feedback: decisionNote.trim(),
        timestamp_seconds: ts !== null && !Number.isNaN(ts) ? ts : null,
      });
      setItemDetail(updated);
      setDecisionNote("");
      setDecisionTimestamp("");
      setNotice("Requested changes and recorded feedback.");
      await loadQueues();
      await loadItems();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not request changes.");
    } finally {
      setActing(false);
    }
  }

  async function handleReject() {
    if (!activeWorkspace || !itemDetail) return;
    setError(null);
    setNotice(null);
    if (decisionNote.trim().length < 3) {
      setError("Please enter a mandatory rejection reason.");
      return;
    }
    setActing(true);
    try {
      const updated = await approvalsApi.reject(activeWorkspace.id, itemDetail.id, {
        reason: decisionNote.trim(),
      });
      setItemDetail(updated);
      setDecisionNote("");
      setNotice("Variation rejected.");
      await loadQueues();
      await loadItems();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reject item.");
    } finally {
      setActing(false);
    }
  }

  async function handleResubmit() {
    if (!activeWorkspace || !itemDetail) return;
    setError(null);
    setNotice(null);
    setActing(true);
    try {
      const updated = await approvalsApi.resubmit(activeWorkspace.id, itemDetail.id, {
        note: decisionNote.trim() || null,
      });
      setItemDetail(updated);
      setDecisionNote("");
      setNotice("Variation resubmitted for review.");
      await loadQueues();
      await loadItems();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not resubmit item.");
    } finally {
      setActing(false);
    }
  }

  async function handleAddComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeWorkspace || !itemDetail || !commentBody.trim()) return;
    setError(null);
    setActing(true);
    try {
      const ts = commentTimestamp.trim() ? Number(commentTimestamp) : null;
      await approvalsApi.addComment(activeWorkspace.id, itemDetail.id, {
        body: commentBody.trim(),
        timestamp_seconds: ts !== null && !Number.isNaN(ts) ? ts : null,
      });
      setCommentBody("");
      setCommentTimestamp("");
      await loadItemDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add comment.");
    } finally {
      setActing(false);
    }
  }

  const allChecked = AUTHENTICITY_CHECKLIST_ITEMS.every((i) => checklist[i.key]);
  const isVariationBlocked =
    itemDetail?.variation?.validation_status === "blocked" ||
    itemDetail?.variation?.validation_status === "insufficient_evidence";

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Approvals"
        badge={
          queueData
            ? `${queueData.quota.used} / ${queueData.quota.limit} queues (${queueData.quota.plan})`
            : "Review Queues"
        }
        description="Review generated ad variations with the mandatory 6-point human authenticity checklist, timestamped comments, blocked-claim overrides, and full audit history."
        actions={
          canManageQueues ? (
            <Button
              variant="accent"
              onClick={() => setShowNewQueue(true)}
              disabled={atQueueLimit}
            >
              <Plus className="h-4 w-4" />
              {atQueueLimit ? "Queue limit reached" : "New approval queue"}
            </Button>
          ) : undefined
        }
      />

      {queueData ? (
        <Card className="bg-secondary/35">
          <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-base">Approval Queue Allowance</CardTitle>
              <CardDescription>
                Starter allows 1 approval queue per workspace; Agency supports 5 separate approval
                queues.
              </CardDescription>
            </div>
            <span className="font-mono text-sm font-medium">
              {queueData.quota.used} / {queueData.quota.limit} used
            </span>
          </CardHeader>
          <CardContent>
            <Progress value={queueData.quota.used} max={queueData.quota.limit} />
          </CardContent>
        </Card>
      ) : null}

      {notice ? (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-800">
          <Check className="h-4 w-4 shrink-0" />
          {notice}
        </div>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
          <span>{error}</span>
        </div>
      ) : null}

      {showNewQueue ? (
        <Card className="border-primary/25 shadow-elevated">
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle>Create Approval Queue</CardTitle>
              <CardDescription>
                Organize brand or client sign-off streams independently.
              </CardDescription>
            </div>
            <Button variant="ghost" size="icon" onClick={() => setShowNewQueue(false)}>
              <X className="h-4 w-4" />
            </Button>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreateQueue} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="q-name">Queue name *</Label>
                <Input
                  id="q-name"
                  placeholder="Primary Brand Review Queue"
                  value={newQueueName}
                  onChange={(e) => setNewQueueName(e.target.value)}
                  required
                  disabled={acting}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="q-desc">Description</Label>
                <textarea
                  id="q-desc"
                  className={textareaClass}
                  placeholder="Final creative sign-off before export."
                  value={newQueueDesc}
                  onChange={(e) => setNewQueueDesc(e.target.value)}
                  disabled={acting}
                />
              </div>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={() => setShowNewQueue(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="accent" disabled={acting}>
                  {acting ? <Loader2 className="h-4 w-4 animate-spin" /> : "Create queue"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {loading ? (
        <Card>
          <CardContent className="py-12 text-center font-mono text-xs text-muted-foreground">
            Loading approval queues...
          </CardContent>
        </Card>
      ) : queueData && queueData.items.length === 0 ? (
        <EmptyState
          icon={CheckSquare}
          title="No approval queues created yet"
          description="Create an approval queue to start routing generated ad variations through human authenticity sign-off."
          actions={
            canManageQueues ? (
              <Button variant="accent" onClick={() => setShowNewQueue(true)}>
                <Plus className="h-4 w-4" />
                Create approval queue
              </Button>
            ) : (
              <Badge variant="outline">Ask a workspace OWNER or ADMIN to create a queue</Badge>
            )
          }
        />
      ) : (
        <>
          {/* Queue selector cards */}
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {queueData?.items.map((q) => {
              const selected = q.id === selectedQueueId;
              return (
                <div
                  key={q.id}
                  onClick={() => setSelectedQueueId(q.id)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => e.key === "Enter" && setSelectedQueueId(q.id)}
                  className={`cursor-pointer rounded-2xl border p-4 transition-all ${
                    selected
                      ? "border-signal/50 bg-card shadow-elevated"
                      : "border-border bg-card/80 hover:border-foreground/25"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="font-display text-base font-semibold text-foreground">
                        {q.name}
                      </div>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {q.description || q.slug}
                      </p>
                    </div>
                    {canManageQueues && q.total_count === 0 ? (
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-7 w-7"
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleDeleteQueue(q.id, q.name);
                        }}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-red-600" />
                      </Button>
                    ) : null}
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5 font-mono text-[10px]">
                    <Badge variant="accent">{q.pending_count} pending</Badge>
                    <Badge variant="warning">{q.changes_requested_count} changes</Badge>
                    <Badge variant="success">{q.approved_count} approved</Badge>
                    <Badge variant="outline">{q.rejected_count} rejected</Badge>
                  </div>
                </div>
              );
            })}
          </div>

          {/* State Filter */}
          <div className="flex flex-wrap gap-2">
            {(
              [
                ["", "All items"],
                ["pending_review", "Pending review"],
                ["changes_requested", "Changes requested"],
                ["approved", "Approved"],
                ["rejected", "Rejected"],
              ] as const
            ).map(([value, label]) => (
              <Button
                key={label}
                size="sm"
                variant={stateFilter === value ? "default" : "outline"}
                onClick={() => setStateFilter(value)}
              >
                {label}
              </Button>
            ))}
          </div>

          {items.length === 0 ? (
            <EmptyState
              icon={CheckSquare}
              title="No variations in this view"
              description="Submit generated variations from Creative Projects to review them here."
              actions={
                <Button variant="outline" asChild>
                  <Link href="/projects">Go to Creative Projects</Link>
                </Button>
              }
            />
          ) : (
            <div className="grid gap-6 lg:grid-cols-12">
              {/* Items List */}
              <div className="space-y-3 lg:col-span-4">
                {items.map((item) => {
                  const st = stateBadge(item.state);
                  const active = item.id === selectedItemId;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setSelectedItemId(item.id)}
                      className={`w-full rounded-2xl border p-4 text-left transition-all ${
                        active
                          ? "border-signal/50 bg-card shadow-elevated"
                          : "border-border bg-card/80 hover:border-foreground/25"
                      }`}
                    >
                      <div className="mb-2 flex flex-wrap items-center justify-between gap-1.5">
                        <Badge variant={st.variant} className="font-mono text-[10px]">
                          {st.label}
                        </Badge>
                        {item.variation ? (
                          <Badge
                            variant={
                              item.variation.validation_status === "passed"
                                ? "success"
                                : "warning"
                            }
                            className="font-mono text-[10px]"
                          >
                            {item.variation.validation_status}
                          </Badge>
                        ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                      </div>
                      <p className="line-clamp-2 text-sm font-medium text-foreground">
                        “{item.variation?.opening_hook || "Variation"}”
                      </p>
                      <div className="mt-2 flex items-center justify-between font-mono text-[10px] text-muted-foreground">
                        <span>{item.variation?.product_name}</span>
                        <span>
                          #{item.submission_count} · {item.comment_count} comments
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>

              {/* Detail Panel */}
              <div className="space-y-6 lg:col-span-8">
                {loadingDetail || !itemDetail ? (
                  <Card>
                    <CardContent className="py-12 text-center font-mono text-xs text-muted-foreground">
                      Loading review details...
                    </CardContent>
                  </Card>
                ) : (
                  <>
                    <Card>
                      <CardHeader>
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge
                              variant={stateBadge(itemDetail.state).variant}
                              className="font-mono text-[10px]"
                            >
                              {stateBadge(itemDetail.state).label}
                            </Badge>
                            {itemDetail.override_used ? (
                              <Badge variant="warning" className="font-mono text-[10px]">
                                Override used
                              </Badge>
                            ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                            <span className="font-mono text-[11px] text-muted-foreground">
                              Submission #{itemDetail.submission_count}
                            </span>
                          </div>
                          {itemDetail.variation ? (
                            <Badge
                              variant={
                                itemDetail.variation.validation_status === "passed"
                                  ? "success"
                                  : "warning"
                              }
                              className="font-mono text-[10px]"
                            >
                              {itemDetail.variation.validation_status === "passed" ? (
                                <CheckCircle2 className="h-3 w-3" />
                              ) : (
                                <ShieldAlert className="h-3 w-3" />
                              )}
                              Validator: {itemDetail.variation.validation_status}
                            </Badge>
                          ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                        </div>
                        <CardTitle className="pt-2 text-xl leading-snug">
                          “{itemDetail.variation?.opening_hook}”
                        </CardTitle>
                        <CardDescription>
                          {itemDetail.variation?.brand_name} ·{" "}
                          {itemDetail.variation?.product_name} ·{" "}
                          {itemDetail.variation?.creative_angle}
                        </CardDescription>
                      </CardHeader>

                      <CardContent className="space-y-4">
                        <div className="rounded-xl border border-border bg-secondary/35 p-3.5 space-y-2">
                          <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                            Caption Sequence
                          </div>
                          {itemDetail.variation?.caption_sequence.map((seg) => (
                            <div key={seg.order} className="flex flex-col gap-0.5 sm:flex-row sm:gap-3 text-sm">
                              <span className="font-mono text-[11px] text-muted-foreground shrink-0">
                                {seg.start_seconds.toFixed(1)}s–{seg.end_seconds.toFixed(1)}s
                              </span>
                              <span>{seg.text}</span>
                            </div>
                          ))}
                        </div>

                        <div className="flex items-center justify-between rounded-xl border border-signal/20 bg-signal-soft/70 px-4 py-2.5 text-sm">
                          <span className="font-mono text-[10px] uppercase tracking-wider text-signal">
                            Closing CTA
                          </span>
                          <span className="font-semibold">{itemDetail.variation?.cta}</span>
                        </div>

                        {itemDetail.variation?.validation_issues &&
                        itemDetail.variation.validation_issues.length > 0 ? (
                          <div className="space-y-1.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950">
                            <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-amber-800">
                              Claim Validator Findings (
                              {itemDetail.variation.validation_issues.length})
                            </div>
                            {itemDetail.variation.validation_issues.map((iss, idx) => (
                              <div key={idx} className="flex items-start gap-2">
                                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700" />
                                <span>
                                  <strong>{iss.field}</strong>: {iss.message}
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}

                        {/* Decision Panel */}
                        {itemDetail.state === "pending_review" && canReview ? (
                          <div className="space-y-4 rounded-2xl border border-border bg-card p-4">
                            <div className="font-display text-sm font-semibold">
                              Human Authenticity Checklist (all 6 required)
                            </div>
                            <div className="grid gap-2 sm:grid-cols-2">
                              {AUTHENTICITY_CHECKLIST_ITEMS.map((c) => (
                                <label
                                  key={c.key}
                                  className="flex cursor-pointer items-start gap-2 rounded-lg border border-border bg-secondary/30 p-2.5 text-xs leading-snug"
                                >
                                  <input
                                    type="checkbox"
                                    checked={checklist[c.key]}
                                    onChange={(e) =>
                                      setChecklist((prev) => ({
                                        ...prev,
                                        [c.key]: e.target.checked,
                                      }))
                                    }
                                    className="mt-0.5 h-4 w-4 accent-[#D94E28]"
                                  />
                                  <span>{c.label}</span>
                                </label>
                              ))}
                            </div>

                            {isVariationBlocked ? (
                              <div className="space-y-2.5 rounded-xl border border-red-200 bg-red-50/70 p-3.5 text-xs text-red-950">
                                <label className="flex cursor-pointer items-start gap-2 font-medium">
                                  <input
                                    type="checkbox"
                                    checked={overrideBlocked}
                                    onChange={(e) => setOverrideBlocked(e.target.checked)}
                                    className="mt-0.5 h-4 w-4 accent-[#D94E28]"
                                  />
                                  <span>
                                    Authorize documented override for blocked variation (logged in
                                    audit trail)
                                  </span>
                                </label>
                                {overrideBlocked ? (
                                  <Input
                                    placeholder="Mandatory override reason (min 10 chars)"
                                    value={overrideReason}
                                    onChange={(e) => setOverrideReason(e.target.value)}
                                  />
                                ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                              </div>
                            ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}

                            <div className="grid gap-3 sm:grid-cols-4">
                              <div className="sm:col-span-3">
                                <Label htmlFor="decision-note" className="text-xs">
                                  Feedback / rejection reason / approval note
                                </Label>
                                <textarea
                                  id="decision-note"
                                  className={`${textareaClass} mt-1`}
                                  placeholder="Required when requesting changes or rejecting..."
                                  value={decisionNote}
                                  onChange={(e) => setDecisionNote(e.target.value)}
                                />
                              </div>
                              <div>
                                <Label htmlFor="decision-ts" className="text-xs">
                                  Timecode (s)
                                </Label>
                                <Input
                                  id="decision-ts"
                                  type="number"
                                  step="0.1"
                                  min="0"
                                  placeholder="2.5"
                                  className="mt-1"
                                  value={decisionTimestamp}
                                  onChange={(e) => setDecisionTimestamp(e.target.value)}
                                />
                              </div>
                            </div>

                            <div className="flex flex-wrap gap-2">
                              <Button
                                variant="accent"
                                onClick={handleApprove}
                                disabled={
                                  acting ||
                                  !allChecked ||
                                  (isVariationBlocked &&
                                    (!overrideBlocked || overrideReason.trim().length < 10))
                                }
                              >
                                <CheckCircle2 className="h-4 w-4" />
                                Approve
                              </Button>
                              <Button
                                variant="outline"
                                onClick={handleRequestChanges}
                                disabled={acting}
                              >
                                <AlertTriangle className="h-4 w-4" />
                                Request changes
                              </Button>
                              <Button
                                variant="destructive"
                                onClick={handleReject}
                                disabled={acting}
                              >
                                <XCircle className="h-4 w-4" />
                                Reject
                              </Button>
                            </div>
                          </div>
                        ) : itemDetail.state === "changes_requested" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-amber-200 bg-amber-50/70 p-4">
                            <p className="text-xs text-amber-900">
                              Changes requested. Previous feedback stays preserved in the timeline
                              when you resubmit.
                            </p>
                            <textarea
                              className={textareaClass}
                              placeholder="Optional note explaining what was updated..."
                              value={decisionNote}
                              onChange={(e) => setDecisionNote(e.target.value)}
                            />
                            <Button variant="accent" onClick={handleResubmit} disabled={acting}>
                              <RefreshCw className="h-4 w-4" />
                              Resubmit for review
                            </Button>
                          </div>
                        ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                      </CardContent>
                    </Card>

                    {/* Comments */}
                    <Card>
                      <CardHeader>
                        <CardTitle className="flex items-center gap-2 text-base">
                          <MessageSquare className="h-4 w-4 text-signal" />
                          Review Comments ({itemDetail.comments.length})
                        </CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div className="space-y-2.5">
                          {itemDetail.comments.length === 0 ? (
                            <p className="text-sm text-muted-foreground">No comments yet.</p>
                          ) : (
                            itemDetail.comments.map((c) => (
                              <div
                                key={c.id}
                                className="rounded-xl border border-border bg-secondary/35 p-3 text-xs"
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-semibold text-foreground">
                                    {c.author?.full_name || "Reviewer"}
                                  </span>
                                  <div className="flex items-center gap-2 font-mono text-[10px] text-muted-foreground">
                                    <Badge variant="outline" className="text-[9px]">
                                      {c.comment_type}
                                    </Badge>
                                    {c.timestamp_seconds !== null ? (
                                      <span>@{c.timestamp_seconds.toFixed(1)}s</span>
                                    ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                                  </div>
                                </div>
                                <p className="mt-1.5 text-sm text-foreground">{c.body}</p>
                              </div>
                            ))
                          )}
                        </div>

                        {canContribute ? (
                          <form onSubmit={handleAddComment} className="space-y-2.5 pt-2">
                            <div className="grid gap-2.5 sm:grid-cols-4">
                              <Input
                                className="sm:col-span-3"
                                placeholder="Add a timestamped review comment..."
                                value={commentBody}
                                onChange={(e) => setCommentBody(e.target.value)}
                              />
                              <Input
                                type="number"
                                step="0.1"
                                min="0"
                                placeholder="Sec (opt)"
                                value={commentTimestamp}
                                onChange={(e) => setCommentTimestamp(e.target.value)}
                              />
                            </div>
                            <Button type="submit" size="sm" variant="outline" disabled={acting}>
                              Add comment
                            </Button>
                          </form>
                        ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                      </CardContent>
                    </Card>

                    {/* Audit History */}
                    <Card>
                      <CardHeader>
                        <CardTitle className="flex items-center gap-2 text-base">
                          <Clock className="h-4 w-4 text-signal" />
                          Audit History ({itemDetail.history.length})
                        </CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-2.5">
                        {itemDetail.history.map((evt) => (
                          <div
                            key={evt.id}
                            className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border px-3 py-2 text-xs"
                          >
                            <div>
                              <span className="font-mono font-semibold text-foreground">
                                {evt.action}
                              </span>
                              {evt.from_state || evt.to_state ? (
                                <span className="ml-2 font-mono text-[10px] text-muted-foreground">
                                  {evt.from_state || "new"} → {evt.to_state || "—"}
                                </span>
                              ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                              <span className="ml-2 text-muted-foreground">
                                by {evt.actor?.full_name || "user"}
                              </span>
                              {evt.reason ? (
                                <p className="mt-0.5 text-muted-foreground">{evt.reason}</p>
                              ) : itemDetail.state === "approved" && canContribute ? (
                          <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-display text-sm font-semibold text-emerald-900">
                                Ready for MP4 Rendering
                              </span>
                              {renderQuota && renderQuota.limit !== null ? (
                                <span className="font-mono text-[11px] text-emerald-800">
                                  {renderQuota.remaining} / {renderQuota.limit} exports remaining
                                </span>
                              ) : null}
                            </div>
                            <div className="grid gap-3 sm:grid-cols-2">
                              <select
                                aria-label="Select source demo video"
                                value={renderSourceId}
                                onChange={(e) => setRenderSourceId(e.target.value)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                <option value="">Select source demo video...</option>
                                {demoVideos.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    {v.original_filename}
                                  </option>
                                ))}
                              </select>
                              <select
                                aria-label="Select output aspect ratio"
                                value={renderRatio}
                                onChange={(e) => setRenderRatio(e.target.value as AspectRatio)}
                                className="flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm"
                              >
                                {ASPECT_RATIO_OPTIONS.map((opt) => (
                                  <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <Link
                                href="/library"
                                className="text-xs font-medium text-emerald-900 underline underline-offset-4"
                              >
                                View render queue &amp; exports →
                              </Link>
                              <Button
                                variant="accent"
                                onClick={() => void handleStartRender()}
                                disabled={
                                  queueingRender ||
                                  !renderSourceId ||
                                  (renderQuota?.remaining === 0)
                                }
                              >
                                {queueingRender ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : null}
                                Start MP4 Render
                              </Button>
                            </div>
                          </div>
                        ) : null}
                            </div>
                            <span className="font-mono text-[10px] text-muted-foreground">
                              {new Date(evt.created_at).toLocaleString()}
                            </span>
                          </div>
                        ))}
                      </CardContent>
                    </Card>
                  </>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
