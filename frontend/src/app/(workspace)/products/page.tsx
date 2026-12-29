"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Check,
  Edit3,
  Loader2,
  Package,
  Plus,
  Search,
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError } from "@/lib/api";
import { brandsApi, type BrandRecord } from "@/lib/brands";
import {
  productsApi,
  type ProductRecord,
  type ProductStatus,
  type VerifiedFact,
} from "@/lib/products";

const textareaClass =
  "flex min-h-[82px] w-full rounded-lg border border-input bg-card px-3.5 py-2 text-sm text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50";

const selectClass =
  "flex h-10 w-full rounded-lg border border-input bg-card px-3 text-sm text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50";

function parseLines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

function parseFacts(text: string): VerifiedFact[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [labelPart, ...rest] = line.split(":");
      const label = labelPart.trim();
      const value = rest.join(":").trim();
      return { label, value: value || label };
    })
    .filter((f) => f.label.length > 0 && f.value.length > 0);
}

function formatFacts(facts: VerifiedFact[]): string {
  return facts.map((f) => `${f.label}: ${f.value}`).join("\n");
}

export default function ProductsPage() {
  const { activeWorkspace } = useAuth();
  const [brands, setBrands] = useState<BrandRecord[]>([]);
  const [products, setProducts] = useState<ProductRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [filterBrandId, setFilterBrandId] = useState("");
  const [filterStatus, setFilterStatus] = useState<ProductStatus | "">("");
  const [searchTerm, setSearchTerm] = useState("");

  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<ProductRecord | null>(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [brandId, setBrandId] = useState("");
  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("");
  const [description, setDescription] = useState("");
  const [productUrl, setProductUrl] = useState("");
  const [price, setPrice] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [status, setStatus] = useState<ProductStatus>("draft");
  const [factsText, setFactsText] = useState("");
  const [approvedClaimsText, setApprovedClaimsText] = useState("");
  const [prohibitedClaimsText, setProhibitedClaimsText] = useState("");

  const canWrite =
    activeWorkspace?.role === "OWNER" ||
    activeWorkspace?.role === "ADMIN" ||
    activeWorkspace?.role === "EDITOR";
  const canDelete = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  const loadData = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const [brandRes, productRes] = await Promise.all([
        brandsApi.list(activeWorkspace.id),
        productsApi.list(activeWorkspace.id, {
          brand_id: filterBrandId || undefined,
          status: filterStatus || undefined,
          search: searchTerm || undefined,
        }),
      ]);
      setBrands(brandRes.items);
      setProducts(productRes);
      if (!brandId && brandRes.items.length > 0) {
        setBrandId(brandRes.items[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load products.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, brandId, filterBrandId, filterStatus, searchTerm]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  function openCreateForm() {
    setEditing(null);
    setBrandId(brands[0]?.id || "");
    setSku("");
    setName("");
    setCategory("");
    setDescription("");
    setProductUrl("");
    setPrice("");
    setCurrency("USD");
    setStatus("draft");
    setFactsText("");
    setApprovedClaimsText("");
    setProhibitedClaimsText("");
    setFormError(null);
    setShowForm(true);
  }

  function openEditForm(product: ProductRecord) {
    setEditing(product);
    setBrandId(product.brand_id);
    setSku(product.sku);
    setName(product.name);
    setCategory(product.category || "");
    setDescription(product.description || "");
    setProductUrl(product.product_url || "");
    setPrice(product.current_price || "");
    setCurrency(product.currency || "USD");
    setStatus(product.status);
    setFactsText(formatFacts(product.verified_facts || []));
    setApprovedClaimsText((product.approved_claims || []).join("\n"));
    setProhibitedClaimsText((product.prohibited_claims || []).join("\n"));
    setFormError(null);
    setShowForm(true);
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeWorkspace) return;
    setFormError(null);
    setNotice(null);

    if (!editing && !brandId) {
      setFormError("Please select a brand first.");
      return;
    }

    const numericPrice = price.trim() ? Number(price) : null;
    if (numericPrice !== null && (Number.isNaN(numericPrice) || numericPrice < 0)) {
      setFormError("Price must be a valid non-negative number.");
      return;
    }

    const commonPayload = {
      sku: sku.trim(),
      name: name.trim(),
      category: category.trim() || null,
      description: description.trim() || null,
      product_url: productUrl.trim() || null,
      current_price: numericPrice,
      currency: currency.trim().toUpperCase() || "USD",
      status,
      verified_facts: parseFacts(factsText),
      approved_claims: parseLines(approvedClaimsText),
      prohibited_claims: parseLines(prohibitedClaimsText),
    };

    setSaving(true);
    try {
      if (editing) {
        await productsApi.update(activeWorkspace.id, editing.id, commonPayload);
        setNotice(`Updated product "${commonPayload.name}".`);
      } else {
        await productsApi.create(activeWorkspace.id, { brand_id: brandId, ...commonPayload });
        setNotice(`Created product "${commonPayload.name}".`);
      }
      setShowForm(false);
      setEditing(null);
      await loadData();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Could not save product.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(product: ProductRecord) {
    if (!activeWorkspace) return;
    setError(null);
    setNotice(null);
    try {
      await productsApi.remove(activeWorkspace.id, product.id);
      setNotice(`Deleted product "${product.name}".`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete product.");
    }
  }

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Products"
        badge={`${products.length} listed`}
        description="Store SKUs, verified product facts, and approved advertising claims separately from general descriptions."
        actions={
          canWrite ? (
            <Button
              variant="accent"
              onClick={openCreateForm}
              disabled={brands.length === 0}
              title={brands.length === 0 ? "Create a brand first" : undefined}
            >
              <Plus className="h-4 w-4" />
              Add product
            </Button>
          ) : undefined
        }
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

      {showForm ? (
        <Card className="border-primary/25 shadow-elevated">
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle>{editing ? `Edit ${editing.name}` : "Add New Product"}</CardTitle>
              <CardDescription>
                Verified facts and approved claims must be entered explicitly by your team —
                website URLs are never auto-promoted as claims.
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
            <form onSubmit={handleSave} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-2">
                  <Label htmlFor="prod-brand">Brand *</Label>
                  <select
                    id="prod-brand"
                    className={selectClass}
                    value={brandId}
                    onChange={(e) => setBrandId(e.target.value)}
                    disabled={Boolean(editing) || saving}
                  >
                    {brands.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="prod-sku">SKU *</Label>
                  <Input
                    id="prod-sku"
                    placeholder="KST-KETTLE-01"
                    value={sku}
                    onChange={(e) => setSku(e.target.value)}
                    disabled={saving}
                    required
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="prod-status">Status</Label>
                  <select
                    id="prod-status"
                    className={selectClass}
                    value={status}
                    onChange={(e) => setStatus(e.target.value as ProductStatus)}
                    disabled={saving}
                  >
                    <option value="draft">Draft</option>
                    <option value="active">Active</option>
                    <option value="archived">Archived</option>
                  </select>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="prod-name">Product name *</Label>
                  <Input
                    id="prod-name"
                    placeholder="Ceramic Gooseneck Kettle"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    disabled={saving}
                    required
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="prod-category">Category</Label>
                  <Input
                    id="prod-category"
                    placeholder="Kitchen & Pour-Over"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    disabled={saving}
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-2 sm:col-span-1">
                  <Label htmlFor="prod-price">Price</Label>
                  <Input
                    id="prod-price"
                    type="number"
                    min="0"
                    step="0.01"
                    placeholder="89.00"
                    value={price}
                    onChange={(e) => setPrice(e.target.value)}
                    disabled={saving}
                  />
                </div>
                <div className="space-y-2 sm:col-span-1">
                  <Label htmlFor="prod-currency">Currency (ISO)</Label>
                  <Input
                    id="prod-currency"
                    maxLength={3}
                    placeholder="USD"
                    value={currency}
                    onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                    disabled={saving}
                    className="font-mono"
                  />
                </div>
                <div className="space-y-2 sm:col-span-1">
                  <Label htmlFor="prod-url">Product URL</Label>
                  <Input
                    id="prod-url"
                    type="url"
                    placeholder="https://..."
                    value={productUrl}
                    onChange={(e) => setProductUrl(e.target.value)}
                    disabled={saving}
                  />
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="prod-desc">General description</Label>
                <textarea
                  id="prod-desc"
                  className={textareaClass}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  disabled={saving}
                />
              </div>

              <div className="grid gap-4 md:grid-cols-3">
                <div className="space-y-2">
                  <Label htmlFor="prod-facts">Verified facts (Label: Value)</Label>
                  <textarea
                    id="prod-facts"
                    className={`${textareaClass} font-mono text-xs`}
                    placeholder={"Capacity: 900 ml\nMaterial: Glazed stoneware"}
                    value={factsText}
                    onChange={(e) => setFactsText(e.target.value)}
                    disabled={saving}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="prod-approved">Approved claims (1 per line)</Label>
                  <textarea
                    id="prod-approved"
                    className={`${textareaClass} font-mono text-xs`}
                    placeholder={"Dishwasher-safe lid\nPrecision gooseneck spout"}
                    value={approvedClaimsText}
                    onChange={(e) => setApprovedClaimsText(e.target.value)}
                    disabled={saving}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="prod-prohibited">Prohibited claims (1 per line)</Label>
                  <textarea
                    id="prod-prohibited"
                    className={`${textareaClass} font-mono text-xs`}
                    placeholder={"Unbreakable\nBoils in 10 seconds"}
                    value={prohibitedClaimsText}
                    onChange={(e) => setProhibitedClaimsText(e.target.value)}
                    disabled={saving}
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2.5 pt-2">
                <Button type="button" variant="outline" onClick={() => setShowForm(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="accent" disabled={saving}>
                  {saving ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Saving...
                    </>
                  ) : editing ? (
                    "Save changes"
                  ) : (
                    "Create product"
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
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search name, SKU, or category..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="pl-9"
            />
          </div>
          <select
            aria-label="Filter by brand"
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
            aria-label="Filter by status"
            className={selectClass}
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value as ProductStatus | "")}
          >
            <option value="">All statuses</option>
            <option value="draft">Draft</option>
            <option value="active">Active</option>
            <option value="archived">Archived</option>
          </select>
        </CardContent>
      </Card>

      {loading ? (
        <Card>
          <CardContent className="py-12 text-center font-mono text-xs text-muted-foreground">
            Loading product catalog...
          </CardContent>
        </Card>
      ) : brands.length === 0 ? (
        <EmptyState
          icon={Package}
          title="Create a brand first"
          description="Every product belongs to a brand profile so verified facts and prohibited claim guardrails stay cleanly scoped."
          actions={
            <Button variant="accent" asChild>
              <Link href="/brands/new">Create brand</Link>
            </Button>
          }
        />
      ) : products.length === 0 ? (
        <EmptyState
          icon={Package}
          title="No products match your view"
          description="Add your first SKU with verified product facts and approved claims so future video variations remain grounded in real details."
          actions={
            canWrite ? (
              <Button variant="accent" onClick={openCreateForm}>
                <Plus className="h-4 w-4" />
                Add product
              </Button>
            ) : undefined
          }
        />
      ) : (
        <Card>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-6">Product</TableHead>
                <TableHead>SKU</TableHead>
                <TableHead>Price</TableHead>
                <TableHead>Facts / Claims</TableHead>
                <TableHead>Assets</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="pr-6 text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {products.map((product) => (
                <TableRow key={product.id}>
                  <TableCell className="pl-6">
                    <div className="font-medium text-foreground">{product.name}</div>
                    <div className="text-xs text-muted-foreground">
                      {product.brand_name}
                      {product.category ? ` · ${product.category}` : ""}
                    </div>
                  </TableCell>
                  <TableCell className="font-mono text-xs">{product.sku}</TableCell>
                  <TableCell className="font-mono text-xs">
                    {product.current_price ? `${product.currency} ${product.current_price}` : "—"}
                  </TableCell>
                  <TableCell className="font-mono text-xs text-muted-foreground">
                    {product.verified_facts.length} facts · {product.approved_claims.length} approved
                  </TableCell>
                  <TableCell className="font-mono text-xs">{product.asset_count}</TableCell>
                  <TableCell>
                    <Badge
                      variant={
                        product.status === "active"
                          ? "success"
                          : product.status === "archived"
                            ? "outline"
                            : "secondary"
                      }
                      className="font-mono text-[10px]"
                    >
                      {product.status}
                    </Badge>
                  </TableCell>
                  <TableCell className="pr-6 text-right">
                    <div className="flex justify-end gap-1.5">
                      {canWrite ? (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => openEditForm(product)}
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </Button>
                      ) : null}
                      {canDelete ? (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleDelete(product)}
                          title="Delete product"
                        >
                          <Trash2 className="h-3.5 w-3.5 text-red-600" />
                        </Button>
                      ) : null}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      )}
    </div>
  );
}
