"use client";

import { useState, type FormEvent } from "react";
import { AlertCircle, Check, Loader2, MessageSquarePlus } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/lib/api";
import { pilotApi, type FeedbackCategory } from "@/lib/pilot";

const CATEGORIES: Array<{ value: FeedbackCategory; label: string }> = [
  { value: "onboarding", label: "Onboarding flow" },
  { value: "creative_quality", label: "Creative quality" },
  { value: "generated_hooks", label: "Generated opening hooks" },
  { value: "caption_accuracy", label: "Caption accuracy" },
  { value: "video_rendering", label: "Video rendering" },
  { value: "export_experience", label: "Export & download experience" },
  { value: "overall_usefulness", label: "Overall product usefulness" },
];

interface PilotFeedbackCardProps {
  workspaceId: string;
}

export function PilotFeedbackCard({ workspaceId }: PilotFeedbackCardProps) {
  const [category, setCategory] = useState<FeedbackCategory>("overall_usefulness");
  const [rating, setRating] = useState<number>(4);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    setSubmitting(true);
    try {
      await pilotApi.submitFeedback(workspaceId, {
        category,
        rating,
        comment: comment.trim() || undefined,
      });
      setComment("");
      setSaved(true);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not save your feedback. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <MessageSquarePlus className="h-5 w-5 text-signal" />
          <CardTitle>Share Pilot Feedback</CardTitle>
        </div>
        <CardDescription>
          Help us improve FrameTest AI for homeware brands. Stored with your workspace context
          only — no extra personal data is collected.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          {error ? (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900">
              <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
              {error}
            </div>
          ) : null}
          {saved ? (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
              <Check className="h-4 w-4 shrink-0" />
              Feedback saved to your workspace. Thank you!
            </div>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="fb-category">Area</Label>
              <select
                id="fb-category"
                value={category}
                onChange={(e) => setCategory(e.target.value as FeedbackCategory)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                {CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <Label>Rating (1 = needs work, 5 = excellent)</Label>
              <div className="flex gap-2">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    onClick={() => setRating(n)}
                    className={`flex h-10 w-10 items-center justify-center rounded-md border font-mono text-sm font-semibold transition-colors ${
                      rating === n
                        ? "border-signal bg-signal text-white"
                        : "border-input bg-background text-foreground hover:bg-secondary"
                    }`}
                  >
                    {n}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="fb-comment">Notes (optional)</Label>
            <textarea
              id="fb-comment"
              rows={2}
              maxLength={2000}
              placeholder="What worked well, or what slowed you down?"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            />
          </div>

          <Button type="submit" disabled={submitting} size="sm">
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            Submit feedback
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
