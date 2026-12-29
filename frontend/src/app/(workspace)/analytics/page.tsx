import { BarChart3 } from "lucide-react";

import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const METRIC_SLOTS = [
  { label: "3-Second Hook Hold Rate", detail: "Compares opening hooks on the same demo" },
  { label: "Click-Through Rate (CTR)", detail: "Evaluates CTA and caption variations" },
  { label: "Export Utilization", detail: "Tracks monthly Brand Starter export quota" },
];

export default function AnalyticsPage() {
  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Analytics"
        badge="Phase 7"
        description="Compare creative test outcomes across opening hooks, caption treatments, and CTAs once real ad campaign data is imported or connected."
      />

      <div className="grid gap-5 md:grid-cols-3">
        {METRIC_SLOTS.map((slot) => (
          <Card key={slot.label}>
            <CardHeader className="pb-2">
              <CardDescription className="font-mono text-[11px] uppercase tracking-wider">
                {slot.label}
              </CardDescription>
              <CardTitle className="font-mono text-3xl text-muted-foreground/60">—</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-muted-foreground">{slot.detail}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <EmptyState
        icon={BarChart3}
        plannedPhase="Phase 7"
        title="No performance metrics available"
        description="FrameTest AI never displays fabricated charts or placeholder ROAS figures. Real campaign CSV imports and ad platform analytics connectors are scheduled for Phase 7."
      />
    </div>
  );
}
