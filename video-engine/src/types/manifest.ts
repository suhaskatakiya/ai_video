import { z } from "zod";

/**
 * Supported ad delivery aspect ratios.
 */
export const AspectRatioSchema = z.enum(["9:16", "1:1", "4:5", "16:9"]);
export type AspectRatio = z.infer<typeof AspectRatioSchema>;

/**
 * Word-level or phrase-level caption cue synchronized to original demo audio.
 */
export const CaptionCueSchema = z.object({
  id: z.string(),
  startMs: z.number().int().nonnegative(),
  endMs: z.number().int().positive(),
  text: z.string().min(1),
  emphasize: z.boolean().default(false),
});
export type CaptionCue = z.infer<typeof CaptionCueSchema>;

/**
 * Opening hook layer rendered before or layered over the first seconds
 * without altering the underlying product demonstration footage.
 */
export const OpeningHookSpecSchema = z.object({
  variantId: z.string(),
  durationMs: z.number().int().min(1000).max(8000).default(3000),
  headline: z.string().min(1),
  subheadline: z.string().optional(),
  backgroundHex: z.string().default("#111214"),
  textHex: z.string().default("#FAF9F6"),
});
export type OpeningHookSpec = z.infer<typeof OpeningHookSpecSchema>;

/**
 * Call-to-action overlay displayed at the tail of the ad variation.
 */
export const CtaOverlaySpecSchema = z.object({
  durationMs: z.number().int().min(1500).max(6000).default(2500),
  label: z.string().min(1),
  destinationHint: z.string().optional(),
  accentHex: z.string().default("#D94E28"),
});
export type CtaOverlaySpec = z.infer<typeof CtaOverlaySpecSchema>;

/**
 * Canonical render manifest produced by the FastAPI backend (`video_rendering` module)
 * and consumed by the Remotion worker starting in Phase 6.
 */
export const RenderManifestSchema = z.object({
  jobId: z.string(),
  workspaceId: z.string(),
  brandId: z.string(),
  aspectRatio: AspectRatioSchema,
  fps: z.number().int().min(24).max(60).default(30),
  sourceDemo: z.object({
    objectKey: z.string(),
    durationMs: z.number().int().positive(),
    sha256Checksum: z.string(),
    preserveOriginalAudio: z.boolean().default(true),
    /** Non-destructive trim range inside the authentic demo footage. */
    trimStartMs: z.number().int().nonnegative().default(0),
    trimEndMs: z.number().int().positive().optional(),
  }),
  openingHook: OpeningHookSpecSchema,
  captions: z.array(CaptionCueSchema).default([]),
  cta: CtaOverlaySpecSchema,
});

export type RenderManifest = z.infer<typeof RenderManifestSchema>;
