"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowRight, ExternalLink, Palette, Plus } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { ApiError } from "@/lib/api";
import { brandsApi, type BrandListResponse } from "@/lib/brands";

export default function BrandsPage() {
  const { activeWorkspace } = useAuth();
  const [data, setData] = useState<BrandListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const canManage = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  const loadBrands = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const res = await brandsApi.list(activeWorkspace.id);
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load brands.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    void loadBrands();
  }, [loadBrands]);

  const atLimit =
    data !== null && data.brand_limit !== null && data.brand_count >= data.brand_limit;

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Brands"
        badge={
          data
            ? data.brand_limit !== null
              ? `${data.brand_count} / ${data.brand_limit} used`
              : `${data.brand_count} brands (Agency)`
            : "Workspace Brands"
        }
        description="Manage brand identity, visual palette, tone of voice, and prohibited claim guardrails for your workspace."
        actions={
          canManage ? (
            <Button variant="accent" asChild={!atLimit} disabled={atLimit}>
              {atLimit ? (
                <>
                  <Plus className="h-4 w-4" />
                  Brand limit reached
                </>
              ) : (
                <Link href="/brands/new">
                  <Plus className="h-4 w-4" />
                  New brand
                </Link>
              )}
            </Button>
          ) : undefined
        }
      />

      {data && data.brand_limit !== null ? (
        <Card className="bg-secondary/35">
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-base">Brand Slot Allowance</CardTitle>
              <span className="font-mono text-xs text-muted-foreground">
                {data.brand_count} / {data.brand_limit} on {activeWorkspace?.plan} plan
              </span>
            </div>
            <CardDescription>
              The Starter plan includes 1 brand per workspace. Future Agency plans unlock multiple
              brands and 5 separate approval queues.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Progress value={data.brand_count} max={data.brand_limit} />
          </CardContent>
        </Card>
      ) : null}

      {error ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
          {error}
        </div>
      ) : null}

      {loading ? (
        <Card>
          <CardContent className="py-12 text-center font-mono text-xs text-muted-foreground">
            Loading brands...
          </CardContent>
        </Card>
      ) : data && data.items.length === 0 ? (
        <EmptyState
          icon={Palette}
          title="No brands created yet"
          description="Create your brand profile first to define visual colors, tone of voice, and prohibited claim guardrails before adding products or uploading media."
          actions={
            canManage ? (
              <Button variant="accent" asChild>
                <Link href="/brands/new">
                  <Plus className="h-4 w-4" />
                  Create your first brand
                </Link>
              </Button>
            ) : (
              <Badge variant="outline">Ask a workspace OWNER or ADMIN to create a brand</Badge>
            )
          }
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {data?.items.map((brand) => (
            <Card key={brand.id} className="flex flex-col transition-shadow hover:shadow-elevated">
              <CardHeader>
                <div className="mb-2 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <span
                      className="h-5 w-5 rounded-full border border-border"
                      style={{ backgroundColor: brand.primary_color || "#111214" }}
                      title={`Primary: ${brand.primary_color || "unset"}`}
                    />
                    <span
                      className="h-5 w-5 rounded-full border border-border"
                      style={{ backgroundColor: brand.secondary_color || "#D94E28" }}
                      title={`Secondary: ${brand.secondary_color || "unset"}`}
                    />
                  </div>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {brand.slug}
                  </Badge>
                </div>
                <CardTitle className="text-xl">{brand.name}</CardTitle>
                <CardDescription>
                  {brand.description || "No brand description added yet."}
                </CardDescription>
              </CardHeader>
              <CardContent className="mt-auto space-y-4">
                <div className="flex flex-wrap gap-2 font-mono text-[11px] text-muted-foreground">
                  <span className="rounded-md border border-border bg-secondary px-2 py-0.5">
                    {brand.product_count} products
                  </span>
                  <span className="rounded-md border border-border bg-secondary px-2 py-0.5">
                    {brand.asset_count} assets
                  </span>
                  <span className="rounded-md border border-border bg-secondary px-2 py-0.5">
                    {brand.prohibited_claims.length} guardrails
                  </span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  {brand.website_url ? (
                    <a
                      href={brand.website_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
                    >
                      Website
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : (
                    <span />
                  )}
                  <Button variant="outline" size="sm" asChild>
                    <Link href={`/brands/${brand.id}`}>
                      Open profile
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
