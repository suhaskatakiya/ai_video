import { CheckSquare, Lock } from "lucide-react";

import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { COMMERCIAL_OFFER } from "@/lib/api";

export default function ApprovalsPage() {
  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Approvals"
        badge="Phase 5"
        description="Review opening hooks, captions, CTA overlays, and authenticity checklists before approving variations for MP4 export."
      />

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">Brand Starter Queue</CardTitle>
              <Badge variant="accent" className="font-mono text-[10px]">
                {COMMERCIAL_OFFER.starter.approvalQueues} Queue
              </Badge>
            </div>
            <CardDescription>Primary brand review queue — 0 items awaiting review.</CardDescription>
          </CardHeader>
          <CardContent className="font-mono text-xs text-muted-foreground">
            States: pending_review → changes_requested → approved / rejected
          </CardContent>
        </Card>

        <Card className="bg-secondary/35">
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2 text-base text-muted-foreground">
                <Lock className="h-4 w-4" />
                Agency Queues (2–5)
              </CardTitle>
              <Badge variant="outline" className="font-mono text-[10px]">
                Future Plan
              </Badge>
            </div>
            <CardDescription>
              The data model supports {COMMERCIAL_OFFER.agency.approvalQueues} separate approval
              queues for the upcoming Agency tier.
            </CardDescription>
          </CardHeader>
          <CardContent className="font-mono text-xs text-muted-foreground">
            Isolated review queues per client or product line
          </CardContent>
        </Card>
      </div>

      <EmptyState
        icon={CheckSquare}
        plannedPhase="Phase 5"
        title="No variations awaiting approval"
        description="When creative review workflows are implemented in Phase 5, every variation will pass through human sign-off with timestamped feedback and claim verification before export."
      />
    </div>
  );
}
