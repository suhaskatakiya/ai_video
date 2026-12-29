import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  plannedPhase?: string;
  note?: string;
  actions?: ReactNode;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  plannedPhase,
  note,
  actions,
}: EmptyStateProps) {
  return (
    <Card className="viewfinder-corners border-dashed bg-card/80">
      <CardContent className="flex flex-col items-center justify-center px-6 py-16 text-center">
        <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-2xl border border-border bg-secondary/70 text-foreground">
          <Icon className="h-6 w-6 stroke-[1.7]" />
        </div>
        {plannedPhase ? (
          <Badge variant="accent" className="mb-3 font-mono text-[11px]">
            Scheduled for {plannedPhase}
          </Badge>
        ) : null}
        <h3 className="font-display text-xl font-semibold tracking-tight text-foreground">
          {title}
        </h3>
        <p className="mt-2.5 max-w-lg text-[15px] leading-relaxed text-muted-foreground">
          {description}
        </p>
        {note ? (
          <p className="mt-3 max-w-md rounded-lg border border-border/80 bg-secondary/50 px-3.5 py-2 text-xs text-muted-foreground">
            {note}
          </p>
        ) : null}
        {actions ? <div className="mt-6 flex flex-wrap justify-center gap-3">{actions}</div> : null}
      </CardContent>
    </Card>
  );
}
