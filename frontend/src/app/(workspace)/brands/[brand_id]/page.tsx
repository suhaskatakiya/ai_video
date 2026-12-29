"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AlertCircle, ArrowLeft, Check, Loader2, Trash2 } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { BrandForm } from "@/components/brands/BrandForm";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError } from "@/lib/api";
import { brandsApi, type BrandRecord, type BrandWritePayload } from "@/lib/brands";

export default function BrandDetailPage() {
  const params = useParams<{ brand_id: string }>();
  const router = useRouter();
  const { activeWorkspace } = useAuth();
  const brandId = params.brand_id;

  const [brand, setBrand] = useState<BrandRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const canManage = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  const loadBrand = useCallback(async () => {
    if (!activeWorkspace || !brandId) return;
    setLoading(true);
    setError(null);
    try {
      const record = await brandsApi.get(activeWorkspace.id, brandId);
      setBrand(record);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load brand.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, brandId]);

  useEffect(() => {
    void loadBrand();
  }, [loadBrand]);

  async function handleUpdate(payload: BrandWritePayload) {
    if (!activeWorkspace || !brand) return;
    setSavedMsg(null);
    const updated = await brandsApi.update(activeWorkspace.id, brand.id, payload);
    setBrand(updated);
    setSavedMsg("Brand profile saved.");
  }

  async function handleDelete() {
    if (!activeWorkspace || !brand) return;
    setError(null);
    setDeleting(true);
    try {
      await brandsApi.remove(activeWorkspace.id, brand.id);
      router.replace("/brands");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete brand.");
      setDeleting(false);
    }
  }

  if (loading) {
    return (
      <Card>
        <CardContent className="flex items-center justify-center py-16 font-mono text-xs text-muted-foreground">
          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          Loading brand profile...
        </CardContent>
      </Card>
    );
  }

  if (!brand) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" size="sm" asChild>
          <Link href="/brands">
            <ArrowLeft className="h-4 w-4" />
            Back to brands
          </Link>
        </Button>
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
          {error || "Brand not found."}
        </div>
      </div>
    );
  }

  return (
    <div className="animate-fade-up space-y-6">
      <Button variant="ghost" size="sm" asChild>
        <Link href="/brands">
          <ArrowLeft className="h-4 w-4" />
          Back to brands
        </Link>
      </Button>

      <PageHeader
        title={brand.name}
        badge={brand.slug}
        description="Update visual style tokens, tone of voice, and advertising claim guardrails."
        actions={
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="font-mono text-[11px]">
              {brand.product_count} products
            </Badge>
            <Badge variant="outline" className="font-mono text-[11px]">
              {brand.asset_count} assets
            </Badge>
          </div>
        }
      />

      {savedMsg ? (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-800">
          <Check className="h-4 w-4" />
          {savedMsg}
        </div>
      ) : null}

      {error ? (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-900">
          <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
          {error}
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Brand Configuration</CardTitle>
          <CardDescription>
            {canManage
              ? "Changes persist directly to PostgreSQL."
              : "Read-only view for your workspace role."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <BrandForm
            key={brand.updated_at}
            initial={brand}
            submitLabel="Save brand changes"
            disabled={!canManage}
            onSubmit={handleUpdate}
          />
        </CardContent>
      </Card>

      {canManage ? (
        <Card className="border-red-200/80 bg-red-50/30">
          <CardHeader>
            <CardTitle className="text-base text-red-900">Safe Brand Deletion</CardTitle>
            <CardDescription className="text-red-800/80">
              Brands with linked products or media assets cannot be deleted until dependent records
              are removed.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button variant="destructive" onClick={handleDelete} disabled={deleting}>
              {deleting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Trash2 className="h-4 w-4" />
              )}
              Delete brand
            </Button>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
