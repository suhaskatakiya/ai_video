"use client";

import Link from "next/link";
import { ArrowRight, CheckCircle2, Circle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import type { OnboardingProgressResponse } from "@/lib/pilot";

interface OnboardingChecklistProps {
  data: OnboardingProgressResponse;
}

export function OnboardingChecklist({ data }: OnboardingChecklistProps) {
  const nextStep = data.steps.find((s) => s.key === data.next_step_key);

  return (
    <Card className="border-primary/20">
      <CardHeader className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Launch Checklist</CardTitle>
            <CardDescription className="mt-1">
              Progress is saved automatically from your real workspace records — leave and resume
              anytime.
            </CardDescription>
          </div>
          <Badge variant={data.completed_steps === data.total_steps ? "success" : "accent"}>
            {data.completed_steps} / {data.total_steps} completed
          </Badge>
        </div>
        <Progress value={data.completed_steps} max={data.total_steps} />
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid gap-2.5 md:grid-cols-3">
          {data.steps.map((step) => {
            const isNext = step.key === data.next_step_key;
            return (
              <Link
                key={step.key}
                href={step.href}
                className={`group flex flex-col justify-between rounded-xl border p-3.5 transition-colors ${
                  step.completed
                    ? "border-emerald-200/80 bg-emerald-50/40"
                    : isNext
                      ? "border-signal/60 bg-signal/5 hover:bg-signal/10"
                      : "border-border bg-card hover:bg-secondary/40"
                }`}
              >
                <div className="flex items-start gap-2.5">
                  {step.completed ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  ) : (
                    <Circle
                      className={`mt-0.5 h-4 w-4 shrink-0 ${
                        isNext ? "text-signal" : "text-muted-foreground/60"
                      }`}
                    />
                  )}
                  <div className="min-w-0 space-y-1">
                    <p className="text-xs font-semibold text-foreground">
                      {step.step_number}. {step.title}
                    </p>
                    <p className="text-[11px] leading-relaxed text-muted-foreground">{step.why}</p>
                  </div>
                </div>
                {isNext ? (
                  <div className="mt-2.5 flex items-center gap-1 text-[11px] font-semibold text-signal">
                    Start next step
                    <ArrowRight className="h-3 w-3 transition-transform group-hover:translate-x-0.5" />
                  </div>
                ) : null}
              </Link>
            );
          })}
        </div>

        {nextStep ? (
          <div className="flex justify-end pt-1">
            <Button size="sm" asChild>
              <Link href={nextStep.href}>
                Continue: {nextStep.title}
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
