"use client";

import { useState, type FormEvent } from "react";
import { AlertCircle, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { BrandRecord, BrandWritePayload } from "@/lib/brands";

interface BrandFormProps {
  initial?: BrandRecord;
  submitLabel: string;
  disabled?: boolean;
  onSubmit: (payload: BrandWritePayload) => Promise<void>;
}

const textareaClass =
  "flex min-h-[88px] w-full rounded-lg border border-input bg-card px-3.5 py-2.5 text-sm text-foreground shadow-sm transition-colors placeholder:text-muted-foreground/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50";

export function BrandForm({ initial, submitLabel, disabled = false, onSubmit }: BrandFormProps) {
  const [name, setName] = useState(initial?.name || "");
  const [description, setDescription] = useState(initial?.description || "");
  const [websiteUrl, setWebsiteUrl] = useState(initial?.website_url || "");
  const [primaryColor, setPrimaryColor] = useState(initial?.primary_color || "#111214");
  const [secondaryColor, setSecondaryColor] = useState(initial?.secondary_color || "#D94E28");
  const [toneOfVoice, setToneOfVoice] = useState(initial?.tone_of_voice || "");
  const [targetAudience, setTargetAudience] = useState(initial?.target_audience || "");
  const [prohibitedClaimsText, setProhibitedClaimsText] = useState(
    (initial?.prohibited_claims || []).join("\n")
  );
  const [guidelines, setGuidelines] = useState(initial?.brand_guidelines || "");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (name.trim().length < 2) {
      setError("Brand name must be at least 2 characters long.");
      return;
    }

    const prohibitedClaims = prohibitedClaimsText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);

    setSubmitting(true);
    try {
      await onSubmit({
        name: name.trim(),
        description: description.trim() || null,
        website_url: websiteUrl.trim() || null,
        primary_color: primaryColor.trim() || null,
        secondary_color: secondaryColor.trim() || null,
        tone_of_voice: toneOfVoice.trim() || null,
        target_audience: targetAudience.trim() || null,
        prohibited_claims: prohibitedClaims,
        brand_guidelines: guidelines.trim() || null,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save brand.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5" noValidate>
      {error ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
          <span>{error}</span>
        </div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="brand-name">Brand name *</Label>
          <Input
            id="brand-name"
            placeholder="Kestrel Homeware"
            value={name}
            onChange={(e) => setName(e.target.value)}
            disabled={disabled || submitting}
            required
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="brand-url">Website URL</Label>
          <Input
            id="brand-url"
            type="url"
            placeholder="https://kestrelhome.com"
            value={websiteUrl}
            onChange={(e) => setWebsiteUrl(e.target.value)}
            disabled={disabled || submitting}
          />
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="brand-desc">Brand description</Label>
        <textarea
          id="brand-desc"
          className={textareaClass}
          placeholder="Minimalist stoneware and everyday kitchen essentials built to last."
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          disabled={disabled || submitting}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="brand-primary-color">Primary color</Label>
          <div className="flex items-center gap-2">
            <input
              type="color"
              aria-label="Pick primary color"
              value={/^#[0-9A-Fa-f]{6}$/.test(primaryColor) ? primaryColor : "#111214"}
              onChange={(e) => setPrimaryColor(e.target.value.toUpperCase())}
              disabled={disabled || submitting}
              className="h-10 w-12 cursor-pointer rounded-lg border border-input bg-card p-1"
            />
            <Input
              id="brand-primary-color"
              value={primaryColor}
              onChange={(e) => setPrimaryColor(e.target.value)}
              placeholder="#111214"
              disabled={disabled || submitting}
              className="font-mono"
            />
          </div>
        </div>
        <div className="space-y-2">
          <Label htmlFor="brand-secondary-color">Secondary / accent color</Label>
          <div className="flex items-center gap-2">
            <input
              type="color"
              aria-label="Pick secondary color"
              value={/^#[0-9A-Fa-f]{6}$/.test(secondaryColor) ? secondaryColor : "#D94E28"}
              onChange={(e) => setSecondaryColor(e.target.value.toUpperCase())}
              disabled={disabled || submitting}
              className="h-10 w-12 cursor-pointer rounded-lg border border-input bg-card p-1"
            />
            <Input
              id="brand-secondary-color"
              value={secondaryColor}
              onChange={(e) => setSecondaryColor(e.target.value)}
              placeholder="#D94E28"
              disabled={disabled || submitting}
              className="font-mono"
            />
          </div>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="brand-tone">Tone of voice</Label>
          <Input
            id="brand-tone"
            placeholder="Authentic, clear, tactile"
            value={toneOfVoice}
            onChange={(e) => setToneOfVoice(e.target.value)}
            disabled={disabled || submitting}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="brand-audience">Target audience</Label>
          <Input
            id="brand-audience"
            placeholder="Design-conscious home cooks"
            value={targetAudience}
            onChange={(e) => setTargetAudience(e.target.value)}
            disabled={disabled || submitting}
          />
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="brand-prohibited">Prohibited claims (one per line)</Label>
        <textarea
          id="brand-prohibited"
          className={`${textareaClass} font-mono text-xs`}
          placeholder={"100% unbreakable\nMedical grade\nGuaranteed lifetime free replacement"}
          value={prohibitedClaimsText}
          onChange={(e) => setProhibitedClaimsText(e.target.value)}
          disabled={disabled || submitting}
        />
        <p className="text-xs text-muted-foreground">
          Claims listed here are blocked from being added as approved product claims and are
          enforced by our deterministic claim validator during AI generation.
        </p>
      </div>

      <div className="space-y-2">
        <Label htmlFor="brand-guidelines">Brand guidelines</Label>
        <textarea
          id="brand-guidelines"
          className={textareaClass}
          placeholder="Keep captions concise, avoid exaggerated urgency, preserve natural lighting."
          value={guidelines}
          onChange={(e) => setGuidelines(e.target.value)}
          disabled={disabled || submitting}
        />
      </div>

      <div className="flex justify-end pt-2">
        <Button type="submit" variant="accent" disabled={disabled || submitting}>
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Saving...
            </>
          ) : (
            submitLabel
          )}
        </Button>
      </div>
    </form>
  );
}
