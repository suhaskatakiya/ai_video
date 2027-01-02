"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Check,
  Download,
  Film,
  ImageIcon,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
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
import {
  assetsApi,
  computeFileSha256,
  formatBytes,
  uploadDirectToPresignedUrl,
  type MediaAssetRecord,
  type MediaType,
} from "@/lib/assets";
import { brandsApi, type BrandRecord } from "@/lib/brands";
import { productsApi, type ProductRecord } from "@/lib/products";
import {
  exportsApi,
  rendersApi,
  type ExportRecord,
  type RenderJobRecord,
  type RenderQuotaResponse,
} from "@/lib/renders";

const selectClass =
  "flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50";

const MEDIA_TYPE_LABELS: Record<MediaType, string> = {
  product_demo_video: "Product Demo Video",
  product_packshot_image: "Packshot Image",
  brand_logo: "Brand Logo",
  supporting_asset: "Supporting Asset",
  exported_video: "Exported MP4",
};

export default function VideoLibraryPage() {
  const { activeWorkspace } = useAuth();
  const [brands, setBrands] = useState<BrandRecord[]>([]);
  const [products, setProducts] = useState<ProductRecord[]>([]);
  const [assets, setAssets] = useState<MediaAssetRecord[]>([]);
  const [exportsList, setExportsList] = useState<ExportRecord[]>([]);
  const [renderJobs, setRenderJobs] = useState<RenderJobRecord[]>([]);
  const [renderQuota, setRenderQuota] = useState<RenderQuotaResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [filterBrandId, setFilterBrandId] = useState("");
  const [filterProductId, setFilterProductId] = useState("");
  const [filterMediaType, setFilterMediaType] = useState<MediaType | "">("");

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadBrandId, setUploadBrandId] = useState("");
  const [uploadProductId, setUploadProductId] = useState("");
  const [uploadMediaType, setUploadMediaType] = useState<MediaType>("product_demo_video");
  const [rightsConfirmed, setRightsConfirmed] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadStage, setUploadStage] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const canUpload =
    activeWorkspace?.role === "OWNER" ||
    activeWorkspace?.role === "ADMIN" ||
    activeWorkspace?.role === "EDITOR";
  const canDelete = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  const loadData = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const [brandRes, productRes, assetRes, expRes, jobsRes, quotaRes] = await Promise.all([
        brandsApi.list(activeWorkspace.id),
        productsApi.list(activeWorkspace.id),
        assetsApi.list(activeWorkspace.id, {
          brand_id: filterBrandId || undefined,
          product_id: filterProductId || undefined,
          media_type: filterMediaType || undefined,
        }),
        exportsApi.list(activeWorkspace.id),
        rendersApi.list(activeWorkspace.id),
        rendersApi.quota(activeWorkspace.id),
      ]);
      setBrands(brandRes.items);
      setProducts(productRes);
      setAssets(assetRes.filter((a) => a.media_type !== "exported_video"));
      setExportsList(expRes);
      setRenderJobs(jobsRes);
      setRenderQuota(quotaRes);
      if (!uploadBrandId && brandRes.items.length > 0) {
        setUploadBrandId(brandRes.items[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load media library.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, filterBrandId, filterMediaType, filterProductId, uploadBrandId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const brandProducts = products.filter((p) => !uploadBrandId || p.brand_id === uploadBrandId);

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeWorkspace) return;
    setUploadError(null);
    setNotice(null);

    if (!uploadBrandId || !selectedFile || !rightsConfirmed) {
      setUploadError("Select a brand, choose a file, and confirm usage rights.");
      return;
    }

    setUploading(true);
    setUploadProgress(0);
    try {
      setUploadStage("Computing SHA-256 checksum...");
      const sha256 = await computeFileSha256(selectedFile);

      setUploadStage("Requesting short-lived presigned URL...");
      const initRes = await assetsApi.initUpload(activeWorkspace.id, {
        brand_id: uploadBrandId,
        product_id: uploadProductId || null,
        filename: selectedFile.name,
        content_type: selectedFile.type || "application/octet-stream",
        file_size: selectedFile.size,
        media_type: uploadMediaType,
        sha256_checksum: sha256,
        rights_confirmation: true,
      });

      setUploadStage("Uploading directly to object storage...");
      await uploadDirectToPresignedUrl(initRes, selectedFile, (pct) => setUploadProgress(pct));

      setUploadStage("Verifying object signature and SHA-256...");
      await assetsApi.completeUpload(activeWorkspace.id, initRes.asset_id, {
        sha256_checksum: sha256,
      });

      setNotice(`Uploaded and verified "${selectedFile.name}".`);
      setSelectedFile(null);
      setRightsConfirmed(false);
      setUploadProgress(0);
      await loadData();
    } catch (err) {
      const reason =
        err instanceof Error
          ? err.message
          : "Upload failed. Ensure S3-compatible storage credentials are configured.";
      setUploadError(
        `${reason} Your existing media was not modified, and you can safely retry this upload.`
      );
    } finally {
      setUploading(false);
      setUploadStage(null);
    }
  }

  async function handleDownloadExport(exp: ExportRecord) {
    if (!activeWorkspace) return;
    setError(null);
    try {
      const dl = await exportsApi.downloadUrl(activeWorkspace.id, exp.id);
      window.open(dl.download_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not generate download URL.");
    }
  }

  async function handleRetryJob(jobId: string) {
    if (!activeWorkspace) return;
    setError(null);
    try {
      await rendersApi.retry(activeWorkspace.id, jobId);
      setNotice(
        "Render job re-queued for retry. No duplicate export or extra quota charge was created."
      );
      await loadData();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? `${err.message} Your previous job record and export history are preserved.`
          : "Could not retry render job. Your previous job record is preserved; try again shortly."
      );
    }
  }

  async function handleCancelJob(jobId: string) {
    if (!activeWorkspace) return;
    setError(null);
    try {
      await rendersApi.cancel(activeWorkspace.id, jobId);
      setNotice("Render job cancelled and reservation released.");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel render job.");
    }
  }

  async function handleDeleteAsset(asset: MediaAssetRecord) {
    if (!activeWorkspace) return;
    setError(null);
    setNotice(null);
    try {
      await assetsApi.remove(activeWorkspace.id, asset.id);
      setNotice(`Deleted "${asset.original_filename}".`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete asset.");
    }
  }

  const activeJobs = renderJobs.filter((j) => j.status !== "completed");

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Video Library & Exports"
        badge={
          renderQuota
            ? renderQuota.limit !== null
              ? `${renderQuota.used} / ${renderQuota.limit} exports`
              : `${renderQuota.total_completed_exports} exports`
            : "Media Library"
        }
        description="Preview and download rendered captioned MP4 ad exports, track active render jobs, and manage immutable original product demonstration footage."
        actions={
          <Button variant="outline" size="sm" onClick={() => void loadData()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      />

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

      {/* Completed MP4 Exports */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-xl font-semibold text-foreground">
            Rendered MP4 Exports ({exportsList.length})
          </h2>
          {renderQuota && renderQuota.limit !== null ? (
            <span className="font-mono text-xs text-muted-foreground">
              {renderQuota.remaining} remaining this month ({renderQuota.billing_period_month})
            </span>
          ) : null}
        </div>

        {loading ? (
          <Card>
            <CardContent className="py-10 text-center font-mono text-xs text-muted-foreground">
              Loading exports...
            </CardContent>
          </Card>
        ) : exportsList.length === 0 ? (
          <EmptyState
            icon={Film}
            title="No exported MP4 videos yet"
            description="Once an approved variation is rendered by the Remotion worker, finished H.264 MP4 previews and secure presigned download links will appear here."
            actions={
              <Button variant="outline" asChild>
                <Link href="/approvals">Go to Approvals to render</Link>
              </Button>
            }
          />
        ) : (
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {exportsList.map((exp) => (
              <Card key={exp.id} className="overflow-hidden">
                <div className="flex aspect-video items-center justify-center border-b border-border bg-primary">
                  {exp.preview_url ? (
                    <video
                      src={exp.preview_url}
                      controls
                      preload="metadata"
                      className="h-full w-full object-contain"
                    />
                  ) : (
                    <Film className="h-8 w-8 text-primary-foreground/60" />
                  )}
                </div>
                <CardHeader className="pb-3">
                  <div className="mb-1 flex flex-wrap items-center gap-1.5">
                    <Badge variant="success" className="font-mono text-[10px]">
                      {exp.aspect_ratio}
                    </Badge>
                    <Badge variant="outline" className="font-mono text-[10px]">
                      {exp.width}×{exp.height}
                    </Badge>
                  </div>
                  <CardTitle className="truncate text-base">
                    {exp.brief_title || "Exported Ad"}
                  </CardTitle>
                  <CardDescription className="truncate text-xs">
                    {exp.brand_name} · {exp.product_name}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs text-muted-foreground">
                  {exp.variation_hook ? (
                    <p className="line-clamp-2 text-foreground">“{exp.variation_hook}”</p>
                  ) : null}
                  <div className="flex items-center justify-between font-mono text-[11px]">
                    <span>{exp.duration_seconds.toFixed(1)}s</span>
                    <span>{formatBytes(exp.file_size)}</span>
                  </div>
                  <div className="flex items-center justify-between pt-1">
                    <span className="font-mono text-[10px]">
                      {new Date(exp.created_at).toLocaleDateString()}
                    </span>
                    <Button
                      size="sm"
                      variant="accent"
                      onClick={() => void handleDownloadExport(exp)}
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download MP4
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </section>

      {/* Active / Failed Render Jobs */}
      {activeJobs.length > 0 ? (
        <section className="space-y-3">
          <h2 className="font-display text-lg font-semibold text-foreground">
            Render Queue &amp; Job History ({activeJobs.length})
          </h2>
          <div className="grid gap-3">
            {activeJobs.map((job) => (
              <Card key={job.id}>
                <CardContent className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge
                        variant={
                          job.status === "failed"
                            ? "warning"
                            : job.status === "cancelled"
                              ? "outline"
                              : "accent"
                        }
                        className="font-mono text-[10px]"
                      >
                        {job.status}
                      </Badge>
                      <span className="font-mono text-xs text-muted-foreground">
                        {job.aspect_ratio} · Attempt {job.attempts}/{job.max_attempts}
                      </span>
                    </div>
                    <p className="text-sm font-medium text-foreground">
                      {job.brief_title} · {job.product_name}
                    </p>
                    {job.status === "processing" || job.status === "queued" ? (
                      <Progress value={job.progress} max={100} />
                    ) : null}
                    {job.error_message ? (
                      <p className="text-xs text-red-700">{job.error_message}</p>
                    ) : null}
                  </div>
                  {canUpload ? (
                    <div className="flex shrink-0 gap-2">
                      {job.status === "failed" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void handleRetryJob(job.id)}
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                          Retry
                        </Button>
                      ) : null}
                      {job.status === "queued" || job.status === "processing" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void handleCancelJob(job.id)}
                        >
                          <XCircle className="h-3.5 w-3.5" />
                          Cancel
                        </Button>
                      ) : null}
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      ) : null}

      {/* Original Uploaded Source Media */}
      <section className="space-y-4">
        <h2 className="font-display text-xl font-semibold text-foreground">
          Original Source Media ({assets.length})
        </h2>

        {canUpload && brands.length > 0 ? (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Upload Original Media</CardTitle>
              <CardDescription>
                MP4, MOV, WEBM (max 250 MB) or JPG, JPEG, PNG, WEBP (max 15 MB). Source footage is
                never overwritten by generated renders.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {uploadError ? (
                <div
                  role="alert"
                  className="mb-4 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-900"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                  <span>{uploadError}</span>
                </div>
              ) : null}

              <form onSubmit={handleUpload} className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="space-y-2">
                    <Label htmlFor="up-brand">Brand *</Label>
                    <select
                      id="up-brand"
                      className={selectClass}
                      value={uploadBrandId}
                      onChange={(e) => {
                        setUploadBrandId(e.target.value);
                        setUploadProductId("");
                      }}
                      disabled={uploading}
                    >
                      {brands.map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="up-product">Linked product (optional)</Label>
                    <select
                      id="up-product"
                      className={selectClass}
                      value={uploadProductId}
                      onChange={(e) => setUploadProductId(e.target.value)}
                      disabled={uploading}
                    >
                      <option value="">No specific product</option>
                      {brandProducts.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} ({p.sku})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="up-type">Media type</Label>
                    <select
                      id="up-type"
                      className={selectClass}
                      value={uploadMediaType}
                      onChange={(e) => setUploadMediaType(e.target.value as MediaType)}
                      disabled={uploading}
                    >
                      <option value="product_demo_video">Product Demo Video</option>
                      <option value="product_packshot_image">Product Packshot Image</option>
                      <option value="brand_logo">Brand Logo</option>
                      <option value="supporting_asset">Supporting Asset</option>
                    </select>
                  </div>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="up-file">Select file *</Label>
                  <Input
                    id="up-file"
                    type="file"
                    accept="video/mp4,video/quicktime,video/webm,image/jpeg,image/png,image/webp"
                    disabled={uploading}
                    onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                  />
                </div>

                <label className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-border bg-secondary/40 p-3 text-xs leading-relaxed">
                  <input
                    type="checkbox"
                    checked={rightsConfirmed}
                    onChange={(e) => setRightsConfirmed(e.target.checked)}
                    disabled={uploading}
                    className="mt-0.5 h-4 w-4 accent-[#D94E28]"
                  />
                  <span>
                    I confirm my brand owns or is authorized to use this uploaded media.
                  </span>
                </label>

                {uploading ? (
                  <div className="space-y-2">
                    <div className="flex justify-between font-mono text-xs">
                      <span>{uploadStage}</span>
                      <span>{uploadProgress}%</span>
                    </div>
                    <Progress value={uploadProgress} max={100} />
                  </div>
                ) : null}

                <div className="flex justify-end">
                  <Button type="submit" variant="accent" disabled={uploading}>
                    {uploading ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Upload className="h-4 w-4" />
                    )}
                    Upload media
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        ) : null}

        <Card className="bg-secondary/35">
          <CardContent className="grid gap-3 py-4 sm:grid-cols-3">
            <select
              aria-label="Filter assets by brand"
              className={selectClass}
              value={filterBrandId}
              onChange={(e) => setFilterBrandId(e.target.value)}
            >
              <option value="">All brands</option>
              {brands.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter assets by product"
              className={selectClass}
              value={filterProductId}
              onChange={(e) => setFilterProductId(e.target.value)}
            >
              <option value="">All products</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter assets by media type"
              className={selectClass}
              value={filterMediaType}
              onChange={(e) => setFilterMediaType(e.target.value as MediaType | "")}
            >
              <option value="">All source types</option>
              <option value="product_demo_video">Product Demo Video</option>
              <option value="product_packshot_image">Packshot Image</option>
              <option value="brand_logo">Brand Logo</option>
              <option value="supporting_asset">Supporting Asset</option>
            </select>
          </CardContent>
        </Card>

        {assets.length > 0 ? (
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {assets.map((asset) => {
              const isVideo = asset.content_type.startsWith("video/");
              return (
                <Card key={asset.id} className="overflow-hidden">
                  <div className="flex aspect-video items-center justify-center border-b border-border bg-secondary/50">
                    {asset.preview_url && isVideo ? (
                      <video
                        src={asset.preview_url}
                        controls
                        preload="metadata"
                        className="h-full w-full object-cover"
                      />
                    ) : asset.preview_url && !isVideo ? (
                      /* eslint-disable-next-line @next/next/no-img-element */
                      <img
                        src={asset.preview_url}
                        alt={asset.original_filename}
                        className="h-full w-full object-contain"
                      />
                    ) : isVideo ? (
                      <Film className="h-8 w-8 text-muted-foreground/60" />
                    ) : (
                      <ImageIcon className="h-8 w-8 text-muted-foreground/60" />
                    )}
                  </div>
                  <CardHeader className="pb-3">
                    <div className="mb-1 flex flex-wrap items-center gap-1.5">
                      <Badge variant="outline" className="font-mono text-[10px]">
                        {MEDIA_TYPE_LABELS[asset.media_type]}
                      </Badge>
                    </div>
                    <CardTitle className="truncate text-base" title={asset.original_filename}>
                      {asset.original_filename}
                    </CardTitle>
                    <CardDescription className="truncate text-xs">
                      {asset.brand_name}
                      {asset.product_name ? ` · ${asset.product_name}` : ""}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs text-muted-foreground">
                    <div className="flex items-center justify-between font-mono text-[11px]">
                      <span>{formatBytes(asset.file_size)}</span>
                      <span>{asset.content_type}</span>
                    </div>
                    <div className="flex items-center justify-between pt-1">
                      <span className="inline-flex items-center gap-1 text-[11px]">
                        <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
                        Rights confirmed
                      </span>
                      {canDelete ? (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => void handleDeleteAsset(asset)}
                        >
                          <Trash2 className="h-3.5 w-3.5 text-red-600" />
                        </Button>
                      ) : null}
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        ) : null}
      </section>
    </div>
  );
}
