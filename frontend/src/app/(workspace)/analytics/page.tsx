"use client";

import { useCallback, useEffect, useState, type ChangeEvent } from "react";
import {
  AlertCircle,
  AlertTriangle,
  BarChart3,
  Check,
  FileSpreadsheet,
  Loader2,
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  analyticsApi,
  type AnalyticsImportRecord,
  type AnalyticsOverviewResponse,
  type CreativeComparisonResponse,
  type CsvPreviewResponse,
  type MappableVariationItem,
} from "@/lib/analytics";
import { ApiError } from "@/lib/api";

const MAPPING_FIELDS: Array<{ key: string; label: string; required?: boolean }> = [
  { key: "reporting_date", label: "Reporting Start Date", required: true },
  { key: "reporting_period_end", label: "Reporting End Date" },
  { key: "external_ad_id", label: "Ad ID" },
  { key: "external_ad_name", label: "Ad Name" },
  { key: "external_campaign_name", label: "Campaign Name" },
  { key: "currency", label: "Currency" },
  { key: "spend", label: "Amount Spent", required: true },
  { key: "impressions", label: "Impressions", required: true },
  { key: "reach", label: "Reach" },
  { key: "link_clicks", label: "Link Clicks" },
  { key: "total_clicks", label: "Total Clicks" },
  { key: "video_views", label: "Video Views" },
  { key: "conversions", label: "Conversions / Purchases" },
  { key: "conversion_value", label: "Conversion Value" },
];

function fmtMoney(val: number | null, currency: string | null): string {
  if (val === null) return "—";
  const prefix = currency ? `${currency} ` : "";
  return `${prefix}${val.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function fmtPct(val: number | null): string {
  return val === null ? "—" : `${val.toFixed(2)}%`;
}

function fmtInt(val: number | null): string {
  return val === null ? "—" : val.toLocaleString();
}

export default function AnalyticsPage() {
  const { activeWorkspace } = useAuth();
  const canImport =
    activeWorkspace?.role === "OWNER" ||
    activeWorkspace?.role === "ADMIN" ||
    activeWorkspace?.role === "EDITOR";

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [briefFilter, setBriefFilter] = useState("");

  const [overview, setOverview] = useState<AnalyticsOverviewResponse | null>(null);
  const [comparison, setComparison] = useState<CreativeComparisonResponse | null>(null);
  const [imports, setImports] = useState<AnalyticsImportRecord[]>([]);
  const [mappable, setMappable] = useState<MappableVariationItem[]>([]);
  const [loading, setLoading] = useState(false);

  // CSV Import Wizard state
  const [csvFilename, setCsvFilename] = useState("");
  const [csvText, setCsvText] = useState("");
  const [preview, setPreview] = useState<CsvPreviewResponse | null>(null);
  const [columnMapping, setColumnMapping] = useState<Record<string, string | null>>({});
  const [adVarMap, setAdVarMap] = useState<Record<string, string>>({});
  const [defaultVariationId, setDefaultVariationId] = useState("");
  const [defaultCurrency, setDefaultCurrency] = useState("USD");
  const [allowReimport, setAllowReimport] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState<string | null>(null);
  const [importResult, setImportResult] = useState<AnalyticsImportRecord | null>(null);

  const loadAll = useCallback(async () => {
    if (!activeWorkspace?.id) return;
    setLoading(true);
    try {
      const filters = {
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        creative_brief_id: briefFilter || undefined,
      };
      const [ov, cmp, imps, vars] = await Promise.all([
        analyticsApi.overview(activeWorkspace.id, filters),
        analyticsApi.comparison(activeWorkspace.id, filters),
        analyticsApi.imports(activeWorkspace.id),
        analyticsApi.mappableVariations(activeWorkspace.id),
      ]);
      setOverview(ov);
      setComparison(cmp);
      setImports(imps);
      setMappable(vars);
    } catch {
      // Keep UI honest with empty/default state
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace?.id, startDate, endDate, briefFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleFileSelect(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file || !activeWorkspace) return;
    setImportError(null);
    setImportResult(null);
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setImportError("Please select a .csv file exported from Meta Ads Manager.");
      return;
    }
    const text = await file.text();
    setCsvFilename(file.name);
    setCsvText(text);
    try {
      const prev = await analyticsApi.previewCsv(activeWorkspace.id, {
        filename: file.name,
        csv_content: text,
      });
      setPreview(prev);
      setColumnMapping(prev.suggested_mapping);
      setAdVarMap({});
    } catch (err) {
      setPreview(null);
      setImportError(err instanceof ApiError ? err.message : "Could not parse CSV file.");
    }
  }

  async function handleConfirmImport() {
    if (!activeWorkspace || !preview || !csvText) return;
    setImportError(null);
    setImportResult(null);

    const adIdentifierMap: Record<string, { variation_id: string }> = {};
    Object.entries(adVarMap).forEach(([ident, varId]) => {
      if (varId) adIdentifierMap[ident] = { variation_id: varId };
    });

    if (Object.keys(adIdentifierMap).length === 0 && !defaultVariationId) {
      setImportError(
        "Map at least one ad identifier or select an explicit target variation before importing."
      );
      return;
    }

    setImporting(true);
    try {
      const res = await analyticsApi.importCsv(activeWorkspace.id, {
        filename: csvFilename,
        csv_content: csvText,
        default_currency: defaultCurrency,
        column_mapping: columnMapping,
        ad_identifier_map: adIdentifierMap,
        default_variation_id: defaultVariationId || null,
        allow_reimport: allowReimport,
      });
      setImportResult(res);
      setPreview(null);
      setCsvText("");
      await loadAll();
    } catch (err) {
      setImportError(err instanceof ApiError ? err.message : "CSV import failed.");
    } finally {
      setImporting(false);
    }
  }

  const briefs = Array.from(
    new Map(mappable.map((v) => [v.creative_brief_id, v.brief_title])).entries()
  );
  const maxCtr = Math.max(
    0.01,
    ...(comparison?.variations.map((v) => v.calculated.ctr_percent ?? 0) ?? [0])
  );
  const clicksTotal = overview?.totals.link_clicks ?? overview?.totals.total_clicks ?? null;

  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Analytics"
        badge="Phase 7 Active"
        description="Compare real Meta Ads Manager results across opening hook variations. Missing metrics are shown as — and never fabricated."
      />

      {/* Date & Brief Filters */}
      <Card>
        <CardContent className="flex flex-wrap items-end gap-4 pt-6">
          <div className="space-y-1.5">
            <Label htmlFor="an-start">Start date</Label>
            <Input
              id="an-start"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-44"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="an-end">End date</Label>
            <Input
              id="an-end"
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-44"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="an-brief">Creative brief</Label>
            <select
              id="an-brief"
              value={briefFilter}
              onChange={(e) => setBriefFilter(e.target.value)}
              className="flex h-10 w-64 rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">All briefs</option>
              {briefs.map(([id, title]) => (
                <option key={id} value={id}>
                  {title}
                </option>
              ))}
            </select>
          </div>
          {(startDate || endDate || briefFilter) ? (
            <Button
              variant="ghost"
              onClick={() => {
                setStartDate("");
                setEndDate("");
                setBriefFilter("");
              }}
            >
              Reset filters
            </Button>
          ) : null}
        </CardContent>
      </Card>

      {/* Performance Overview KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            label: "Total Spend",
            value: overview?.has_data
              ? fmtMoney(overview.totals.spend, overview.currency)
              : "—",
          },
          {
            label: "Impressions",
            value: overview?.has_data ? fmtInt(overview.totals.impressions) : "—",
          },
          { label: "Clicks", value: overview?.has_data ? fmtInt(clicksTotal) : "—" },
          {
            label: "Average CTR",
            value: overview?.has_data ? fmtPct(overview.calculated.ctr_percent) : "—",
          },
          {
            label: "Average CPC",
            value: overview?.has_data
              ? fmtMoney(overview.calculated.cpc, overview.currency)
              : "—",
          },
          {
            label: "Conversions",
            value: overview?.has_data ? fmtInt(overview.totals.conversions) : "—",
          },
          {
            label: "Average CPA",
            value: overview?.has_data
              ? fmtMoney(overview.calculated.cpa, overview.currency)
              : "—",
          },
          {
            label: "ROAS",
            value:
              overview?.has_data && overview.calculated.roas !== null
                ? `${overview.calculated.roas.toFixed(2)}x`
                : "—",
          },
        ].map((card) => (
          <Card key={card.label}>
            <CardHeader className="pb-2">
              <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
                {card.label}
              </CardDescription>
              <CardTitle className="font-mono text-2xl">{card.value}</CardTitle>
            </CardHeader>
          </Card>
        ))}
      </div>

      {/* Creative Comparison + Insights */}
      {loading ? (
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading imported performance metrics...
        </div>
      ) : comparison && comparison.variations.length > 0 ? (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Creative Opening Comparison</CardTitle>
              <CardDescription>
                Side-by-side comparison of opening hook variations linked explicitly to your
                imported Meta Ads Manager rows.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {/* Simple deterministic CTR bar visualization */}
              <div className="space-y-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  CTR Comparison
                </p>
                {comparison.variations.map((v) => {
                  const pct = v.calculated.ctr_percent;
                  const width = pct !== null ? Math.max(4, Math.round((pct / maxCtr) * 100)) : 0;
                  return (
                    <div key={v.variation_id} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="truncate font-medium text-foreground">
                          V{v.variation_index}: {v.opening_hook}
                        </span>
                        <span className="ml-4 shrink-0 font-mono text-muted-foreground">
                          {fmtPct(pct)} ({fmtInt(v.totals.impressions)} impr.)
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-secondary">
                        {pct !== null ? (
                          <div
                            className="h-full rounded-full bg-signal transition-all"
                            style={{ width: `${width}%` }}
                          />
                        ) : null}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Variation</TableHead>
                      <TableHead>Product / Brief</TableHead>
                      <TableHead className="text-right">Spend</TableHead>
                      <TableHead className="text-right">Impr.</TableHead>
                      <TableHead className="text-right">CTR</TableHead>
                      <TableHead className="text-right">CPC</TableHead>
                      <TableHead className="text-right">Conv.</TableHead>
                      <TableHead className="text-right">CPA</TableHead>
                      <TableHead className="text-right">ROAS</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {comparison.variations.map((v) => (
                      <TableRow key={v.variation_id}>
                        <TableCell className="max-w-xs">
                          <div className="flex items-center gap-2">
                            <Badge variant="outline" className="font-mono text-[10px]">
                              V{v.variation_index}
                            </Badge>
                            <span className="truncate text-sm font-medium">{v.opening_hook}</span>
                          </div>
                          {v.export_preview_url ? (
                            <a
                              href={v.export_preview_url}
                              target="_blank"
                              rel="noreferrer"
                              className="mt-1 inline-block text-xs text-signal underline"
                            >
                              Preview exported MP4
                            </a>
                          ) : null}
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          <div className="font-medium text-foreground">{v.product_name}</div>
                          <div>{v.brief_title}</div>
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {fmtMoney(v.totals.spend, v.currency)}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {fmtInt(v.totals.impressions)}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {fmtPct(v.calculated.ctr_percent)}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {fmtMoney(v.calculated.cpc, v.currency)}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {fmtInt(v.totals.conversions)}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {fmtMoney(v.calculated.cpa, v.currency)}
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {v.calculated.roas !== null ? `${v.calculated.roas.toFixed(2)}x` : "—"}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>

          {comparison.insights.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Evidence-Based Observations</CardTitle>
                <CardDescription>
                  Calculated strictly from imported numbers over the selected period. No AI
                  speculation or fabricated significance claims.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                {comparison.insights.map((ins, i) => (
                  <div
                    key={`${ins.kind}-${i}`}
                    className="flex items-start gap-2 rounded-lg border bg-secondary/30 px-3 py-2 text-xs"
                  >
                    {ins.kind === "insufficient_impressions" ||
                    ins.kind === "mixed_currencies" ? (
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                    ) : (
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-signal" />
                    )}
                    <span>{ins.message}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : (
        <EmptyState
          icon={BarChart3}
          plannedPhase="CSV Ready"
          title="No imported performance metrics yet"
          description="Export a campaign/ad report CSV from Meta Ads Manager, upload it below, map each ad explicitly to a FrameTest AI variation, and compare opening hooks accurately."
        />
      )}

      {/* Meta Ads Manager CSV Import Interface */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-5 w-5 text-signal" />
            <CardTitle>Import Meta Ads Manager CSV</CardTitle>
          </div>
          <CardDescription>
            Columns are auto-suggested and validated. Rows are never guessed onto variations; map
            each ad identifier explicitly below.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {!canImport ? (
            <p className="text-xs text-muted-foreground">
              Only OWNER, ADMIN, or EDITOR members can import performance reports.
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-4">
                <Label
                  htmlFor="meta-csv-upload"
                  className="inline-flex cursor-pointer items-center gap-2 rounded-md border border-dashed border-primary/40 bg-secondary/30 px-4 py-2.5 text-sm font-medium hover:bg-secondary/60"
                >
                  <Upload className="h-4 w-4" />
                  Select Meta CSV file
                </Label>
                <input
                  id="meta-csv-upload"
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(e) => void handleFileSelect(e)}
                  className="hidden"
                />
                <div className="flex items-center gap-2">
                  <Label htmlFor="default-currency" className="text-xs">
                    Default currency
                  </Label>
                  <Input
                    id="default-currency"
                    value={defaultCurrency}
                    onChange={(e) => setDefaultCurrency(e.target.value.toUpperCase())}
                    maxLength={3}
                    className="w-20 font-mono uppercase"
                  />
                </div>
                {csvFilename ? (
                  <span className="font-mono text-xs text-muted-foreground">{csvFilename}</span>
                ) : null}
              </div>

              {importError ? (
                <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                  {importError}
                </div>
              ) : null}

              {importResult ? (
                <div className="space-y-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
                  <p className="font-semibold">
                    Import {importResult.status}: {importResult.imported_rows} imported,{" "}
                    {importResult.updated_rows} updated, {importResult.error_rows} errors.
                  </p>
                  {importResult.row_errors.length > 0 ? (
                    <ul className="list-disc pl-5 text-red-900">
                      {importResult.row_errors.slice(0, 10).map((err, i) => (
                        <li key={i}>
                          Row {err.row_number}: {err.message}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ) : null}

              {preview ? (
                <div className="space-y-5 rounded-lg border bg-secondary/20 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-medium">
                      Preview: {preview.total_rows} data rows detected
                    </p>
                    <label className="flex items-center gap-2 text-xs text-muted-foreground">
                      <input
                        type="checkbox"
                        checked={allowReimport}
                        onChange={(e) => setAllowReimport(e.target.checked)}
                      />
                      Allow re-importing identical file (updates matching rows)
                    </label>
                  </div>

                  {/* Column Mapping */}
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {MAPPING_FIELDS.map((field) => (
                      <div key={field.key} className="space-y-1">
                        <Label className="text-xs">
                          {field.label}
                          {field.required ? <span className="text-red-600"> *</span> : null}
                        </Label>
                        <select
                          value={columnMapping[field.key] || ""}
                          onChange={(e) =>
                            setColumnMapping((prev) => ({
                              ...prev,
                              [field.key]: e.target.value || null,
                            }))
                          }
                          className="flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                        >
                          <option value="">— Not mapped —</option>
                          {preview.headers.map((h) => (
                            <option key={h} value={h}>
                              {h}
                            </option>
                          ))}
                        </select>
                      </div>
                    ))}
                  </div>

                  {/* Explicit Variation Mapping */}
                  <div className="space-y-3 border-t pt-4">
                    <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      Map Ads to FrameTest AI Variations
                    </p>
                    {preview.distinct_ad_identifiers.length > 0 ? (
                      <div className="space-y-2">
                        {preview.distinct_ad_identifiers.map((ident) => (
                          <div key={ident} className="flex flex-wrap items-center gap-3">
                            <Badge variant="outline" className="font-mono text-xs">
                              {ident}
                            </Badge>
                            <select
                              value={adVarMap[ident] || ""}
                              onChange={(e) =>
                                setAdVarMap((prev) => ({ ...prev, [ident]: e.target.value }))
                              }
                              className="flex h-9 min-w-[260px] flex-1 rounded-md border border-input bg-background px-2 text-xs"
                            >
                              <option value="">— Select variation —</option>
                              {mappable.map((v) => (
                                <option key={v.variation_id} value={v.variation_id}>
                                  {v.product_name} · {v.brief_title} · V{v.variation_index}:{" "}
                                  {v.opening_hook.slice(0, 50)}
                                </option>
                              ))}
                            </select>
                          </div>
                        ))}
                      </div>
                    ) : null}

                    <div className="space-y-1">
                      <Label className="text-xs">
                        Fallback target variation (only used if a row has no Ad ID/Name mapping)
                      </Label>
                      <select
                        value={defaultVariationId}
                        onChange={(e) => setDefaultVariationId(e.target.value)}
                        className="flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                      >
                        <option value="">— Require per-ad mapping —</option>
                        {mappable.map((v) => (
                          <option key={v.variation_id} value={v.variation_id}>
                            {v.product_name} · {v.brief_title} · V{v.variation_index}:{" "}
                            {v.opening_hook.slice(0, 60)}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="flex gap-2">
                    <Button disabled={importing} onClick={() => void handleConfirmImport()}>
                      {importing ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                      Confirm &amp; Import CSV
                    </Button>
                    <Button variant="outline" onClick={() => setPreview(null)}>
                      Cancel
                    </Button>
                  </div>
                </div>
              ) : null}
            </>
          )}
        </CardContent>
      </Card>

      {/* Import History */}
      {imports.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Import History</CardTitle>
          </CardHeader>
          <CardContent className="px-0 pb-2">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="pl-6">File</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Imported</TableHead>
                  <TableHead className="text-right">Updated</TableHead>
                  <TableHead className="text-right">Errors</TableHead>
                  <TableHead className="pr-6 text-right">Date</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {imports.map((imp) => (
                  <TableRow key={imp.id}>
                    <TableCell className="pl-6 font-mono text-xs">{imp.original_filename}</TableCell>
                    <TableCell>
                      <Badge
                        variant={imp.status === "completed" ? "success" : "outline"}
                        className="font-mono text-[10px]"
                      >
                        {imp.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs">
                      {imp.imported_rows}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs">
                      {imp.updated_rows}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs">{imp.error_rows}</TableCell>
                    <TableCell className="pr-6 text-right font-mono text-xs text-muted-foreground">
                      {new Date(imp.created_at).toLocaleDateString()}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
