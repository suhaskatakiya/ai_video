import { FolderKanban, Plus } from "lucide-react";

import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { COMMERCIAL_OFFER } from "@/lib/api";

export default function CreativeProjectsPage() {
  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Creative Projects"
        badge="Phase 4"
        description="Organize monthly product creative briefs, opening hook variations, synchronized captions, and CTA test matrices from each source demonstration."
        actions={
          <Button disabled>
            <Plus className="h-4 w-4" />
            New creative brief (Phase 4)
          </Button>
        }
      />

      <Card>
        <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="text-base">Monthly Creative Brief Allowance</CardTitle>
            <CardDescription>
              Brand Starter includes {COMMERCIAL_OFFER.starter.monthlyBriefs} product creative
              briefs per billing month.
            </CardDescription>
          </div>
          <span className="font-mono text-sm font-medium text-foreground">
            0 / {COMMERCIAL_OFFER.starter.monthlyBriefs} used
          </span>
        </CardHeader>
        <CardContent>
          <Progress value={0} max={COMMERCIAL_OFFER.starter.monthlyBriefs} />
        </CardContent>
      </Card>

      <EmptyState
        icon={FolderKanban}
        plannedPhase="Phase 4"
        title="No creative briefs yet"
        description="After the Gemini AI integration adapter is configured in Phase 4, each creative brief will generate grounded opening hook, caption, and CTA options strictly from your verified product facts."
        note="GEMINI_API_KEY is not configured in Phase 1; no AI outputs are simulated."
      />
    </div>
  );
}
