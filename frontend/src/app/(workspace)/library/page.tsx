"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Check,
  Film,
  ImageIcon,
  Loader2,
  ShieldCheck,
  Trash2,
  Upload,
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

const selectClass =
  "flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50";

const MEDIA_TYPE_LABELS: Record<MediaType, string> = {
  product_demo_video: "Product Demo Video",
  product_packshot_image: "Packshot Image",
  brand_logo: "Brand Logo",
  supporting_asset: "Supporting Asset",
};

export default function VideoLibraryPage() {
  const { activeWorkspace } = useAuth();
  const [brands, setBrands] = useState<BrandRecord[]>([]);
  const [products, setProducts] = useState<ProductRecord[]>([]);
  const [assets, setAssets] = useState<MediaAssetRecord[]>([]);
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
      const [brandRes, productRes, assetRes] = await Promise.all([
        brandsApi.list(activeWorkspace.id),
        productsApi.list(activeWorkspace.id),
        assetsApi.list(activeWorkspace.id, {
          brand_id: filterBrandId || undefined,
          product_id: filterProductId || undefined,
          media_type: filterMediaType || undefined,
        }),
      ]);
      setBrands(brandRes.items);
      setProducts(productRes);
      setAssets(assetRes);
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

    if (!uploadBrandId) {
      setUploadError("Please select a brand.");
      return;
    }
    if (!selectedFile) {
      setUploadError("Please choose a video or image file.");
      return;
    }
    if (!rightsConfirmed) {
      setUploadError(
        "Please confirm that you own or are authorized to use this media before uploading."
      );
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
      setUploadError(
        err instanceof Error
          ? err.message
          : "Upload failed. Ensure S3-compatible storage credentials are configured."
      );
    } finally {
      setUploading(false);
      setUploadStage(null);
    }
  }

  async function handleDelete(asset: MediaAssetRecord) {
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

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Video Library"
        badge={`${assets.length} assets`}
        description="Upload original product demonstration footage, packshots, and brand logos directly to S3-compatible storage with SHA-256 integrity checks."
      />

      {notice ? (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-800">
          <Check className="h-4 w-4 shrink-0" />
          {notice}
        </div>
      ) : null}

      {error ? (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-900">
          <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
          {error}
        </div>
      ) : null}

      {canUpload && brands.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Upload Original Media</CardTitle>
            <CardDescription>
              Supported videos: MP4, MOV, WEBM (up to 250 MB). Supported images: JPG, JPEG, PNG,
              WEBP (up to 15 MB). Files upload directly to object storage via presigned PUT URLs.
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
                {selectedFile ? (
                  <p className="font-mono text-xs text-muted-foreground">
                    Selected: {selectedFile.name} · {formatBytes(selectedFile.size)} ·{" "}
                    {selectedFile.type || "unknown MIME"}
                  </p>
                ) : null}
              </div>

              <label className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-border bg-secondary/40 p-3.5 text-xs leading-relaxed text-foreground">
                <input
                  type="checkbox"
                  checked={rightsConfirmed}
                  onChange={(e) => setRightsConfirmed(e.target.checked)}
                  disabled={uploading}
                  className="mt-0.5 h-4 w-4 rounded border-input accent-[#D94E28]"
                />
                <span>
                  I confirm that my brand owns or is authorized to use this uploaded media.{" "}
                  <span className="text-muted-foreground">
                    (FrameTest AI records your confirmation; automated copyright verification is not
                    performed.)
                  </span>
                </span>
              </label>

              {uploading ? (
                <div className="space-y-2 rounded-xl border border-border bg-card p-3.5">
                  <div className="flex items-center justify-between font-mono text-xs">
                    <span className="text-muted-foreground">{uploadStage}</span>
                    <span className="font-medium text-foreground">{uploadProgress}%</span>
                  </div>
                  <Progress value={uploadProgress} max={100} />
                </div>
              ) : null}

              <div className="flex justify-end">
                <Button type="submit" variant="accent" disabled={uploading}>
                  {uploading ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Uploading...
                    </>
                  ) : (
                    <>
                      <Upload className="h-4 w-4" />
                      Upload media
                    </>
                  )}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {/* Filters */}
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
            <option value="">All media types</option>
            <option value="product_demo_video">Product Demo Video</option>
            <option value="product_packshot_image">Packshot Image</option>
            <option value="brand_logo">Brand Logo</option>
            <option value="supporting_asset">Supporting Asset</option>
          </select>
        </CardContent>
      </Card>

      {loading ? (
        <Card>
          <CardContent className="py-12 text-center font-mono text-xs text-muted-foreground">
            Loading media library...
          </CardContent>
        </Card>
      ) : brands.length === 0 ? (
        <EmptyState
          icon={Film}
          title="Create a brand before uploading media"
          description="Uploaded assets are scoped to your workspace and brand for strict tenant isolation."
          actions={
            <Button variant="accent" asChild>
              <Link href="/brands/new">Create brand</Link>
            </Button>
          }
        />
      ) : assets.length === 0 ? (
        <EmptyState
          icon={Film}
          title="No media assets uploaded yet"
          description="Upload your original product demonstration videos, packshots, and brand logos above. Configure S3_* credentials in backend/.env to enable live uploads."
        />
      ) : (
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
                    <Badge
                      variant={
                        asset.upload_status === "uploaded"
                          ? "success"
                          : asset.upload_status === "failed"
                            ? "warning"
                            : "outline"
                      }
                      className="font-mono text-[10px]"
                    >
                      {asset.upload_status}
                    </Badge>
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
                  {asset.sha256_checksum ? (
                    <div
                      className="truncate rounded-md border border-border bg-secondary/40 px-2 py-1 font-mono text-[10px]"
                      title={asset.sha256_checksum}
                    >
                      SHA-256: {asset.sha256_checksum.slice(0, 16)}…
                    </div>
                  ) : null}
                  <div className="flex items-center justify-between pt-1">
                    <span className="inline-flex items-center gap-1 text-[11px]">
                      <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
                      {asset.usage_rights_status === "merchant_confirmed"
                        ? "Rights confirmed"
                        : "Unconfirmed"}
                    </span>
                    {canDelete ? (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleDelete(asset)}
                        title="Delete asset"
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
      )}
    </div>
  );
}
