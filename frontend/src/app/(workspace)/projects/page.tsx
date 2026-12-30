"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock,
  FolderKanban,
  History,
  Info,
  Loader2,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
  X,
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
import {
  aiApi,
  PLATFORM_LABELS,
  type AIGenerationRunRecord,
  type BriefQuotaResponse,
  type BriefStatus,
  type CreativeBriefRecord,
  type CreativePlatform,
  type VariationValidationStatus,
} from "@/lib/ai";
import { ApiError } from "@/lib/api";
import {
  approvalsApi,
  type ApprovalItemRecord,
  type ApprovalQueueRecord,
} from "@/lib/approvals";
import { assetsApi, type MediaAssetRecord } from "@/lib/assets";
import {
  ASPECT_RATIO_OPTIONS,
  rendersApi,
  type AspectRatio,
  type RenderQuotaResponse,
} from "@/lib/renders";
import { brandsApi, type BrandRecord } from "@/lib/brands";
import { productsApi, type ProductRecord } from "@/lib/products";

const selectClass =
  "flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50";

const textareaClass =
  "flex min-h-[82px] w-full rounded-lg border border-input bg-card px-3.5 py-2 text-sm text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50";

function briefStatusBadge(status: BriefStatus): {
  label: string;
  variant: "success" | "warning" | "outline" | "accent" | "secondary";
} {
  switch (status) {
    case "generated":
      return { label: "Generated", variant: "success" };
    case "needs_review":
      return { label: "Needs review", variant: "warning" };
    case "insufficient_evidence":
      return { label: "Insufficient evidence", variant: "warning" };
    case "archived":
      return { label: "Archived", variant: "outline" };
    default:
      return { label: "Draft", variant: "secondary" };
  }
}

function validationBadge(status: VariationValidationStatus): {
  label: string;
  variant: "success" | "warning" | "outline";
} {
  switch (status) {
    case "passed":
      return { label: "Validated", variant: "success" };
    case "warnings":
      return { label: "Warnings", variant: "warning" };
    case "blocked":
      return { label: "Blocked", variant: "warning" };
    default:
      return { label: "Insufficient evidence", variant: "outline" };
  }
}

export default function CreativeProjectsPage() {
  const { activeWorkspace } = useAuth();
  const [brands, setBrands] = useState<BrandRecord[]>([]);
  const [products, setProducts] = useState<ProductRecord[]>([]);
  const [videos, setVideos] = useState<MediaAssetRecord[]>([]);
  const [briefs, setBriefs] = useState<CreativeBriefRecord[]>([]);
  const [approvalQueues, setApprovalQueues] = useState<ApprovalQueueRecord[]>([]);
  const [approvedByVariation, setApprovedByVariation] = useState<
    Record<string, ApprovalItemRecord>
  >({});
  const [renderQuota, setRenderQuota] = useState<RenderQuotaResponse | null>(null);
  const [renderRatio, setRenderRatio] = useState<AspectRatio>("9:16");
  const [submittingVarId, setSubmittingVarId] = useState<string | null>(null);
  const [quota, setQuota] = useState<BriefQuotaResponse | null>(null);
  const [geminiConfigured, setGeminiConfigured] = useState<boolean | null>(null);

  const [selectedBriefId, setSelectedBriefId] = useState<string | null>(null);
  const [runs, setRuns] = useState<AIGenerationRunRecord[]>([]);
  const [loadingRuns, setLoadingRuns] = useState(false);
  const [showHistory, setShowHistory] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [showForm, setShowForm] = useState(false);
  const [savingBrief, setSavingBrief] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [brandId, setBrandId] = useState("");
  const [productId, setProductId] = useState("");
  const [sourceDemoAssetId, setSourceDemoAssetId] = useState("");
  const [title, setTitle] = useState("");
  const [campaignObjective, setCampaignObjective] = useState("Product demonstration conversion");
  const [targetAudience, setTargetAudience] = useState("");
  const [platform, setPlatform] = useState<CreativePlatform>("instagram_reels");
  const [tone, setTone] = useState("");
  const [creativeAngle, setCreativeAngle] = useState("");
  const [instructions, setInstructions] = useState("");

  const canWrite =
    activeWorkspace?.role === "OWNER" ||
    activeWorkspace?.role === "ADMIN" ||
    activeWorkspace?.role === "EDITOR";
  const canDelete = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  const loadRuns = useCallback(
    async (briefId: string) => {
      if (!activeWorkspace) return;
      setLoadingRuns(true);
      try {
        const list = await aiApi.listRuns(activeWorkspace.id, briefId);
        setRuns(list);
      } catch {
        setRuns([]);
      } finally {
        setLoadingRuns(false);
      }
    },
    [activeWorkspace]
  );

  const loadAll = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const [statusRes, quotaRes, brandRes, productRes, assetRes, briefRes, queueRes, rQuota] =
        await Promise.all([
          aiApi.status().catch(() => null),
          aiApi.quota(activeWorkspace.id),
          brandsApi.list(activeWorkspace.id),
          productsApi.list(activeWorkspace.id),
          assetsApi.list(activeWorkspace.id, {
            media_type: "product_demo_video",
            upload_status: "uploaded",
          }),
          aiApi.listBriefs(activeWorkspace.id),
          approvalsApi.listQueues(activeWorkspace.id).catch(() => null),
          rendersApi.quota(activeWorkspace.id).catch(() => null),
        ]);

      if (statusRes) {
        setGeminiConfigured(!statusRes.summary.includes("not configured"));
      }
      if (rQuota) {
        setRenderQuota(rQuota);
      }
      if (queueRes) {
        const activeQs = queueRes.items.filter((q) => q.is_active);
        setApprovalQueues(activeQs);
        const approvedMap: Record<string, ApprovalItemRecord> = {};
        await Promise.all(
          activeQs.map((q) =>
            approvalsApi
              .listQueueItems(activeWorkspace.id, q.id, "approved")
              .then((items) => {
                items.forEach((it) => {
                  approvedMap[it.variation_id] = it;
                });
              })
              .catch(() => null)
          )
        );
        setApprovedByVariation(approvedMap);
      }
      setQuota(quotaRes);
      setBrands(brandRes.items);
      setProducts(productRes);
      setVideos(assetRes);
      setBriefs(briefRes);

      if (!brandId && brandRes.items.length > 0) {
        setBrandId(brandRes.items[0].id);
      }
      if (briefRes.length > 0) {
        setSelectedBriefId((prev) =>
          prev && briefRes.some((b) => b.id === prev) ? prev : briefRes[0].id
        );
      } else {
        setSelectedBriefId(null);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load creative projects.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, brandId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (selectedBriefId) {
      void loadRuns(selectedBriefId);
    } else {
      setRuns([]);
    }
  }, [selectedBriefId, loadRuns]);

  const brandProducts = products.filter((p) => !brandId || p.brand_id === brandId);
  const selectedProductObj = products.find((p) => p.id === productId);
  const selectedBrief = briefs.find((b) => b.id === selectedBriefId) || null;
  const brandVideos = videos.filter((v) => !brandId || v.brand_id === brandId);
  const atQuotaLimit = quota !== null && quota.limit !== null && quota.used >= quota.limit;

  function openCreateForm() {
    const defaultBrand = brands[0]?.id || "";
    const firstProduct = products.find((p) => p.brand_id === defaultBrand)?.id || "";
    setBrandId(defaultBrand);
    setProductId(firstProduct);
    setSourceDemoAssetId("");
    setTitle("");
    setCampaignObjective("Product demonstration conversion");
    setTargetAudience("");
    setPlatform("instagram_reels");
    setTone("");
    setCreativeAngle("");
    setInstructions("");
    setFormError(null);
    setShowForm(true);
  }

  async function handleCreateBrief(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeWorkspace) return;
    setFormError(null);
    setNotice(null);

    if (!brandId || !productId) {
      setFormError("Please select both a brand and a product.");
      return;
    }
    if (title.trim().length < 2) {
      setFormError("Brief title must be at least 2 characters.");
      return;
    }

    setSavingBrief(true);
    try {
      const created = await aiApi.createBrief(activeWorkspace.id, {
        brand_id: brandId,
        product_id: productId,
        source_demo_asset_id: sourceDemoAssetId || null,
        title: title.trim(),
        campaign_objective: campaignObjective.trim(),
        target_audience: targetAudience.trim() || null,
        platform,
        tone: tone.trim() || null,
        creative_angle: creativeAngle.trim() || null,
        instructions: instructions.trim() || null,
      });
      setShowForm(false);
      setNotice(`Created creative brief "${created.title}".`);
      await loadAll();
      setSelectedBriefId(created.id);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Could not create creative brief.");
    } finally {
      setSavingBrief(false);
    }
  }

  async function handleGenerate(brief: CreativeBriefRecord) {
    if (!activeWorkspace) return;
    setError(null);
    setNotice(null);
    setGenerating(true);
    try {
      const result = await aiApi.generate(activeWorkspace.id, brief.id);
      if (result.run.insufficient_evidence) {
        setError(
          result.run.error_message ||
            "Insufficient verified evidence on the linked product to generate variations."
        );
      } else {
        setNotice(
          `Generated ${result.variations.length} variations (Run #${result.run.run_number}). Review validation badges carefully.`
        );
      }
      await loadAll();
      setSelectedBriefId(brief.id);
      await loadRuns(brief.id);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Generation failed. Check backend Gemini configuration."
      );
      await loadRuns(brief.id);
    } finally {
      setGenerating(false);
    }
  }

  async function handleDeleteBrief(brief: CreativeBriefRecord) {
    if (!activeWorkspace) return;
    setError(null);
    setNotice(null);
    try {
      await aiApi.deleteBrief(activeWorkspace.id, brief.id);
      setNotice(`Deleted brief "${brief.title}".`);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete creative brief.");
    }
  }

  async function handleSendToQueue(variationId: string, queueId: string) {
    if (!activeWorkspace) return;
    setError(null);
    setNotice(null);
    setSubmittingVarId(variationId);
    try {
      await approvalsApi.submitVariation(activeWorkspace.id, {
        queue_id: queueId,
        variation_id: variationId,
      });
      setNotice("Variation submitted to approval queue. Open Approvals to review.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit variation for review.");
    } finally {
      setSubmittingVarId(null);
    }
  }

  async function handleRenderApproved(variationId: string, approvalItem: ApprovalItemRecord) {
    if (!activeWorkspace) return;
    const sourceId = selectedBrief?.source_demo_asset_id || videos[0]?.id;
    if (!sourceId) {
      setError("Upload a source product demonstration video in Library before rendering.");
      return;
    }
    setError(null);
    setNotice(null);
    setSubmittingVarId(variationId);
    try {
      const job = await rendersApi.create(activeWorkspace.id, {
        approval_item_id: approvalItem.id,
        variation_id: variationId,
        source_media_id: sourceId,
        aspect_ratio: renderRatio,
      });
      setNotice(
        `Queued ${job.aspect_ratio} MP4 render (${job.id.slice(0, 8)}…). Open Library to track progress.`
      );
      const q = await rendersApi.quota(activeWorkspace.id).catch(() => null);
      if (q) setRenderQuota(q);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start render job.");
    } finally {
      setSubmittingVarId(null);
    }
  }

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Creative Projects"
        badge={
          quota
            ? quota.limit !== null
              ? `${quota.used} / ${quota.limit} briefs (${quota.billing_period_month})`
              : `${quota.used} briefs (Agency)`
            : "Creative Briefs"
        }
        description="Create grounded product creative briefs and generate three distinct opening hook, caption sequence, and CTA variations audited against your approved claims."
        actions={
          canWrite ? (
            <Button
              variant="accent"
              onClick={openCreateForm}
              disabled={brands.length === 0 || products.length === 0 || atQuotaLimit}
              title={
                atQuotaLimit
                  ? "Monthly Starter creative brief limit reached"
                  : products.length === 0
                    ? "Create a brand and product first"
                    : undefined
              }
            >
              <Plus className="h-4 w-4" />
              {atQuotaLimit ? "Monthly limit reached" : "New creative brief"}
            </Button>
          ) : undefined
        }
      />

      {/* Monthly Quota Bar */}
      {quota && quota.limit !== null ? (
        <Card className="bg-secondary/35">
          <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-base">Monthly Creative Brief Allowance</CardTitle>
              <CardDescription>
                The {quota.plan} plan includes {quota.limit} creative briefs per calendar month (
                {quota.billing_period_month} UTC). Enforced atomically on the backend.
              </CardDescription>
            </div>
            <span className="font-mono text-sm font-medium text-foreground">
              {quota.used} / {quota.limit} used
            </span>
          </CardHeader>
          <CardContent>
            <Progress value={quota.used} max={quota.limit} />
          </CardContent>
        </Card>
      ) : null}

      {/* Honest Gemini configuration notice */}
      {geminiConfigured === false ? (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/90 p-3.5 text-xs leading-relaxed text-amber-900">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <span>
            <strong>GEMINI_API_KEY is not configured</strong> on the backend server. You can create
            and manage creative briefs now; live variation generation returns an honest{" "}
            <code className="font-mono">503 external_service_unavailable</code> until a server-side
            Gemini API key is supplied in <code className="font-mono">backend/.env</code>.
          </span>
        </div>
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

      {/* Create Brief Form */}
      {showForm ? (
        <Card className="border-primary/25 shadow-elevated">
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle>New Creative Brief</CardTitle>
              <CardDescription>
                Instructions and descriptions are treated strictly as untrusted data — only verified
                product facts and approved claims can be used in generated ads.
              </CardDescription>
            </div>
            <Button variant="ghost" size="icon" onClick={() => setShowForm(false)}>
              <X className="h-4 w-4" />
            </Button>
          </CardHeader>
          <CardContent>
            {formError ? (
              <div className="mb-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
                <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
                {formError}
              </div>
            ) : null}

            <form onSubmit={handleCreateBrief} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-2">
                  <Label htmlFor="brief-brand">Brand *</Label>
                  <select
                    id="brief-brand"
                    className={selectClass}
                    value={brandId}
                    onChange={(e) => {
                      const nextBrand = e.target.value;
                      setBrandId(nextBrand);
                      const first = products.find((p) => p.brand_id === nextBrand)?.id || "";
                      setProductId(first);
                      setSourceDemoAssetId("");
                    }}
                    disabled={savingBrief}
                  >
                    {brands.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="brief-product">Product *</Label>
                  <select
                    id="brief-product"
                    className={selectClass}
                    value={productId}
                    onChange={(e) => setProductId(e.target.value)}
                    disabled={savingBrief}
                  >
                    <option value="">Select product...</option>
                    {brandProducts.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.sku})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="brief-platform">Platform *</Label>
                  <select
                    id="brief-platform"
                    className={selectClass}
                    value={platform}
                    onChange={(e) => setPlatform(e.target.value as CreativePlatform)}
                    disabled={savingBrief}
                  >
                    {Object.entries(PLATFORM_LABELS).map(([key, label]) => (
                      <option key={key} value={key}>
                        {label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {selectedProductObj ? (
                <div className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-secondary/40 px-3.5 py-2.5 text-xs">
                  <span className="font-medium text-foreground">Grounding evidence:</span>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {selectedProductObj.verified_facts.length} verified facts
                  </Badge>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {selectedProductObj.approved_claims.length} approved claims
                  </Badge>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {selectedProductObj.prohibited_claims.length} prohibited claims
                  </Badge>
                  {selectedProductObj.verified_facts.length === 0 &&
                  selectedProductObj.approved_claims.length === 0 ? (
                    <span className="text-amber-700">
                      Add verified facts or approved claims on this product before generating.
                    </span>
                  ) : null}
                </div>
              ) : null}

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="brief-title">Brief title *</Label>
                  <Input
                    id="brief-title"
                    placeholder="Spring Pour-Over Hook Test"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    disabled={savingBrief}
                    required
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="brief-objective">Campaign objective *</Label>
                  <Input
                    id="brief-objective"
                    placeholder="Drive product page clicks from cold traffic"
                    value={campaignObjective}
                    onChange={(e) => setCampaignObjective(e.target.value)}
                    disabled={savingBrief}
                    required
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-2">
                  <Label htmlFor="brief-audience">Target audience</Label>
                  <Input
                    id="brief-audience"
                    placeholder="Home coffee enthusiasts"
                    value={targetAudience}
                    onChange={(e) => setTargetAudience(e.target.value)}
                    disabled={savingBrief}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="brief-tone">Tone</Label>
                  <Input
                    id="brief-tone"
                    placeholder="Calm, clear, tactile"
                    value={tone}
                    onChange={(e) => setTone(e.target.value)}
                    disabled={savingBrief}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="brief-angle">Creative angle</Label>
                  <Input
                    id="brief-angle"
                    placeholder="Real kitchen utility"
                    value={creativeAngle}
                    onChange={(e) => setCreativeAngle(e.target.value)}
                    disabled={savingBrief}
                  />
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="brief-demo">Linked source demo video (optional)</Label>
                <select
                  id="brief-demo"
                  className={selectClass}
                  value={sourceDemoAssetId}
                  onChange={(e) => setSourceDemoAssetId(e.target.value)}
                  disabled={savingBrief}
                >
                  <option value="">No source video selected yet</option>
                  {brandVideos.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.original_filename}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="brief-instructions">Additional instructions</Label>
                <textarea
                  id="brief-instructions"
                  className={textareaClass}
                  placeholder="Keep hooks punchy under 3 seconds. Focus strictly on authentic pour-over demonstration."
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                  disabled={savingBrief}
                />
              </div>

              <div className="flex justify-end gap-2.5 pt-2">
                <Button type="button" variant="outline" onClick={() => setShowForm(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="accent" disabled={savingBrief}>
                  {savingBrief ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Creating brief...
                    </>
                  ) : (
                    "Create brief"
                  )}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {/* Main Content */}
      {loading ? (
        <Card>
          <CardContent className="py-12 text-center font-mono text-xs text-muted-foreground">
            Loading creative projects...
          </CardContent>
        </Card>
      ) : brands.length === 0 || products.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title={brands.length === 0 ? "Create a brand first" : "Add a product first"}
          description="Creative briefs must link to a brand and a product with verified facts or approved advertising claims."
          actions={
            <Button variant="accent" asChild>
              <Link href={brands.length === 0 ? "/brands/new" : "/products"}>
                {brands.length === 0 ? "Create brand" : "Go to products"}
              </Link>
            </Button>
          }
        />
      ) : briefs.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No creative briefs yet"
          description="Create your first brief to draft three distinct, claim-validated opening hooks, caption sequences, and CTAs from your verified product facts."
          actions={
            canWrite && !atQuotaLimit ? (
              <Button variant="accent" onClick={openCreateForm}>
                <Plus className="h-4 w-4" />
                Create first brief
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Brief List */}
          <div className="space-y-3 lg:col-span-4">
            <div className="px-1 font-mono text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
              Briefs ({briefs.length})
            </div>
            {briefs.map((b) => {
              const badge = briefStatusBadge(b.status);
              const selected = b.id === selectedBriefId;
              return (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => setSelectedBriefId(b.id)}
                  className={`w-full rounded-2xl border p-4 text-left transition-all ${
                    selected
                      ? "border-signal/50 bg-card shadow-elevated"
                      : "border-border bg-card/80 hover:border-foreground/25"
                  }`}
                >
                  <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                    <Badge variant={badge.variant} className="font-mono text-[10px]">
                      {badge.label}
                    </Badge>
                    <span className="font-mono text-[10px] text-muted-foreground">
                      {b.run_count} {b.run_count === 1 ? "run" : "runs"}
                    </span>
                  </div>
                  <div className="font-display text-base font-semibold text-foreground">
                    {b.title}
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    {b.brand_name} · {b.product_name}
                  </div>
                  <div className="mt-2 font-mono text-[10px] text-muted-foreground">
                    {PLATFORM_LABELS[b.platform]}
                  </div>
                </button>
              );
            })}
          </div>

          {/* Selected Brief Detail */}
          <div className="space-y-6 lg:col-span-8">
            {selectedBrief ? (
              <>
                <Card>
                  <CardHeader>
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge
                            variant={briefStatusBadge(selectedBrief.status).variant}
                            className="font-mono text-[10px]"
                          >
                            {briefStatusBadge(selectedBrief.status).label}
                          </Badge>
                          <Badge variant="outline" className="font-mono text-[10px]">
                            {PLATFORM_LABELS[selectedBrief.platform]}
                          </Badge>
                        </div>
                        <CardTitle className="text-2xl">{selectedBrief.title}</CardTitle>
                        <CardDescription>
                          {selectedBrief.brand_name} · {selectedBrief.product_name} (
                          {selectedBrief.product_sku})
                        </CardDescription>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        {canWrite ? (
                          <Button
                            variant="accent"
                            onClick={() => handleGenerate(selectedBrief)}
                            disabled={generating}
                          >
                            {generating ? (
                              <>
                                <Loader2 className="h-4 w-4 animate-spin" />
                                Generating...
                              </>
                            ) : selectedBrief.run_count > 0 ? (
                              <>
                                <RefreshCw className="h-4 w-4" />
                                Regenerate 3 variations
                              </>
                            ) : (
                              <>
                                <Sparkles className="h-4 w-4" />
                                Generate 3 variations
                              </>
                            )}
                          </Button>
                        ) : null}
                        {canDelete ? (
                          <Button
                            variant="outline"
                            size="icon"
                            title="Delete brief"
                            onClick={() => handleDeleteBrief(selectedBrief)}
                          >
                            <Trash2 className="h-4 w-4 text-red-600" />
                          </Button>
                        ) : null}
                      </div>
                    </div>
                  </CardHeader>

                  <CardContent className="space-y-4">
                    <div className="grid gap-3 text-sm sm:grid-cols-2">
                      <div className="rounded-xl border border-border bg-secondary/40 p-3">
                        <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                          Objective
                        </div>
                        <p className="mt-1 text-foreground">{selectedBrief.campaign_objective}</p>
                      </div>
                      <div className="rounded-xl border border-border bg-secondary/40 p-3">
                        <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                          Audience / Tone
                        </div>
                        <p className="mt-1 text-foreground">
                          {selectedBrief.target_audience || "General brand audience"}
                          {selectedBrief.tone ? ` · ${selectedBrief.tone}` : ""}
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-muted-foreground">
                      <span className="rounded-md border border-border bg-card px-2.5 py-1">
                        {selectedBrief.verified_fact_count} verified facts
                      </span>
                      <span className="rounded-md border border-border bg-card px-2.5 py-1">
                        {selectedBrief.approved_claim_count} approved claims
                      </span>
                      <span className="rounded-md border border-border bg-card px-2.5 py-1">
                        {selectedBrief.prohibited_claim_count} prohibited guardrails
                      </span>
                    </div>

                    {selectedBrief.verified_fact_count === 0 &&
                    selectedBrief.approved_claim_count === 0 ? (
                      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
                        <span className="flex items-center gap-2">
                          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-700" />
                          This product has no verified facts or approved claims yet.
                        </span>
                        <Button variant="outline" size="sm" asChild>
                          <Link href="/products">Add evidence in Products</Link>
                        </Button>
                      </div>
                    ) : null}
                  </CardContent>
                </Card>

                {/* Active 3 Variations */}
                <div className="space-y-4">
                  <div className="flex items-center justify-between px-1">
                    <h2 className="font-display text-lg font-semibold text-foreground">
                      Generated Variations ({selectedBrief.active_variations.length})
                    </h2>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setShowHistory((v) => !v)}
                    >
                      <History className="h-4 w-4" />
                      {showHistory ? "Hide history" : `Generation history (${runs.length})`}
                    </Button>
                  </div>

                  {selectedBrief.active_variations.length === 0 ? (
                    <Card className="border-dashed">
                      <CardContent className="py-12 text-center text-sm text-muted-foreground">
                        No variations generated yet. Click{" "}
                        <strong className="text-foreground">Generate 3 variations</strong> above to
                        create grounded opening hooks, captions, and CTAs.
                      </CardContent>
                    </Card>
                  ) : (
                    <div className="grid gap-5">
                      {selectedBrief.active_variations.map((variation) => {
                        const valBadge = validationBadge(variation.validation_status);
                        return (
                          <Card
                            key={variation.id}
                            className={
                              variation.validation_status === "blocked"
                                ? "border-amber-300"
                                : ""
                            }
                          >
                            <CardHeader className="pb-4">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex items-center gap-2">
                                  <span className="rounded-md bg-primary px-2 py-0.5 font-mono text-[11px] font-medium text-primary-foreground">
                                    V{variation.variation_index}
                                  </span>
                                  <span className="font-mono text-xs text-muted-foreground">
                                    {variation.creative_angle}
                                  </span>
                                </div>
                                <Badge variant={valBadge.variant} className="font-mono text-[10px]">
                                  {variation.validation_status === "passed" ? (
                                    <CheckCircle2 className="h-3 w-3" />
                                  ) : (
                                    <ShieldAlert className="h-3 w-3" />
                                  )}
                                  {valBadge.label}
                                </Badge>
                              </div>
                              <CardTitle className="pt-2 text-lg leading-snug">
                                “{variation.opening_hook}”
                              </CardTitle>
                              <CardDescription>{variation.rationale}</CardDescription>
                            </CardHeader>

                            <CardContent className="space-y-4">
                              {/* Caption Sequence */}
                              <div className="rounded-xl border border-border bg-secondary/35 p-3.5">
                                <div className="mb-2 font-mono text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                                  Caption Sequence
                                </div>
                                <div className="space-y-2">
                                  {variation.caption_sequence.map((seg) => (
                                    <div
                                      key={seg.order}
                                      className="flex flex-col gap-0.5 sm:flex-row sm:items-baseline sm:gap-3"
                                    >
                                      <span className="shrink-0 font-mono text-[11px] text-muted-foreground">
                                        {seg.start_seconds.toFixed(1)}s –{" "}
                                        {seg.end_seconds.toFixed(1)}s
                                      </span>
                                      <span className="text-sm text-foreground">{seg.text}</span>
                                    </div>
                                  ))}
                                </div>
                              </div>

                              {/* CTA */}
                              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-signal/20 bg-signal-soft/70 px-4 py-2.5">
                                <span className="font-mono text-[10px] font-medium uppercase tracking-wider text-signal">
                                  Closing CTA
                                </span>
                                <span className="text-sm font-semibold text-foreground">
                                  {variation.cta}
                                </span>
                              </div>

                              {/* Claims Used */}
                              {variation.claims_used.length > 0 ? (
                                <div className="space-y-1.5">
                                  <div className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                                    Grounded Claims Cited
                                  </div>
                                  <div className="flex flex-wrap gap-1.5">
                                    {variation.claims_used.map((claim) => (
                                      <Badge
                                        key={claim}
                                        variant="outline"
                                        className="bg-card text-[11px] font-normal"
                                      >
                                        {claim}
                                      </Badge>
                                    ))}
                                  </div>
                                </div>
                              ) : null}

                              {/* Validation Warnings / Errors */}
                              {variation.validation_issues.length > 0 ? (
                                <div className="space-y-2 rounded-xl border border-amber-200 bg-amber-50/80 p-3.5">
                                  <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-amber-800">
                                    Claim Validator Findings ({variation.validation_issues.length})
                                  </div>
                                  {variation.validation_issues.map((issue, i) => (
                                    <div
                                      key={`${issue.code}-${i}`}
                                      className="flex items-start gap-2 text-xs text-amber-950"
                                    >
                                      {issue.severity === "error" ? (
                                        <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600" />
                                      ) : (
                                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                                      )}
                                      <span>
                                        <strong className="font-mono text-[10px] uppercase">
                                          {issue.field}
                                        </strong>
                                        : {issue.message}
                                      </span>
                                    </div>
                                  ))}
                                </div>
                              ) : null}

                              {canWrite ? (
                                <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
                                  {approvedByVariation[variation.id] ? (
                                    <>
                                      {renderQuota && renderQuota.limit !== null ? (
                                        <span className="mr-auto font-mono text-[10px] text-muted-foreground">
                                          Export quota: {renderQuota.remaining} /{" "}
                                          {renderQuota.limit} left
                                        </span>
                                      ) : null}
                                      <select
                                        aria-label="Render aspect ratio"
                                        value={renderRatio}
                                        onChange={(e) =>
                                          setRenderRatio(e.target.value as AspectRatio)
                                        }
                                        className="h-8 rounded-md border border-input bg-card px-2 font-mono text-[11px]"
                                      >
                                        {ASPECT_RATIO_OPTIONS.map((opt) => (
                                          <option key={opt.value} value={opt.value}>
                                            {opt.value}
                                          </option>
                                        ))}
                                      </select>
                                      <Button
                                        size="sm"
                                        variant="accent"
                                        disabled={
                                          submittingVarId === variation.id ||
                                          renderQuota?.remaining === 0
                                        }
                                        onClick={() =>
                                          handleRenderApproved(
                                            variation.id,
                                            approvedByVariation[variation.id]
                                          )
                                        }
                                      >
                                        {submittingVarId === variation.id ? (
                                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                                        ) : null}
                                        Render MP4
                                      </Button>
                                    </>
                                  ) : approvalQueues.length > 0 ? (
                                    <Button
                                      size="sm"
                                      variant="outline"
                                      disabled={submittingVarId === variation.id}
                                      onClick={() =>
                                        handleSendToQueue(variation.id, approvalQueues[0].id)
                                      }
                                    >
                                      {submittingVarId === variation.id ? (
                                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                                      ) : null}
                                      Send to “{approvalQueues[0].name}”
                                    </Button>
                                  ) : (
                                    <Button size="sm" variant="outline" asChild>
                                      <Link href="/approvals">Create queue to submit</Link>
                                    </Button>
                                  )}
                                </div>
                              ) : null}
                            </CardContent>
                          </Card>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Generation History Audit Panel */}
                {showHistory ? (
                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">Generation History &amp; Audit Trail</CardTitle>
                      <CardDescription>
                        Immutable record of every generation run, prompt version, latency, and
                        injection signal check.
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      {loadingRuns ? (
                        <p className="font-mono text-xs text-muted-foreground">Loading runs...</p>
                      ) : runs.length === 0 ? (
                        <p className="text-sm text-muted-foreground">No generation runs yet.</p>
                      ) : (
                        runs.map((run) => (
                          <div
                            key={run.id}
                            className="rounded-xl border border-border bg-secondary/35 p-3.5 text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex items-center gap-2">
                                <span className="font-mono font-semibold text-foreground">
                                  Run #{run.run_number}
                                </span>
                                <Badge variant="outline" className="font-mono text-[10px]">
                                  {run.status}
                                </Badge>
                                <span className="font-mono text-[10px] text-muted-foreground">
                                  {run.provider} / {run.model}
                                </span>
                              </div>
                              <span className="inline-flex items-center gap-1 font-mono text-[10px] text-muted-foreground">
                                <Clock className="h-3 w-3" />
                                {run.latency_ms !== null ? `${run.latency_ms}ms` : "—"} ·{" "}
                                {run.prompt_version}
                              </span>
                            </div>
                            {run.error_message ? (
                              <p className="mt-2 text-amber-800">{run.error_message}</p>
                            ) : null}
                            {run.prompt_injection_flags.length > 0 ? (
                              <p className="mt-1.5 font-mono text-[10px] text-amber-800">
                                Injection signals flagged:{" "}
                                {run.prompt_injection_flags.join(", ")}
                              </p>
                            ) : null}
                          </div>
                        ))
                      )}
                    </CardContent>
                  </Card>
                ) : null}
              </>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
