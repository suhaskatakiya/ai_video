import { z } from "zod";

/**
 * Supported ad delivery aspect ratios.
 */
export const AspectRatioSchema = z.enum(["9:16", "4:5", "1:1", "16:9"]);
export type AspectRatio = z.infer<typeof AspectRatioSchema>;

/**
 * Word-level or phrase-level caption cue synchronized to the demonstration footage.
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
 * Opening hook overlay rendered at the beginning of the ad without altering
 * the underlying authentic product demonstration footage.
 */
export const OpeningHookSpecSchema = z.object({
  variantId: z.string(),
  durationMs: z.number().int().min(1000).max(8000).default(3000),
  headline: z.string().min(1),
  subheadline: z.string().optional(),
  position: z.enum(["top", "center-lower"]).default("top"),
  backgroundHex: z.string().default("#111214"),
  textHex: z.string().default("#FAF9F6"),
});
export type OpeningHookSpec = z.infer<typeof OpeningHookSpecSchema>;

/**
 * Call-to-action overlay displayed at the tail of the ad variation.
 */
export const CtaOverlaySpecSchema = z.object({
  durationMs: z.number().int().min(1000).max(8000).default(2500),
  label: z.string().min(1),
  destinationHint: z.string().optional(),
  position: z.enum(["bottom", "center"]).default("bottom"),
  accentHex: z.string().default("#D94E28"),
  textHex: z.string().default("#FFFFFF"),
});
export type CtaOverlaySpec = z.infer<typeof CtaOverlaySpecSchema>;

/**
 * Brand visual styling snapshot locked at render initiation.
 */
export const BrandStyleSchema = z.object({
  name: z.string().min(1),
  primaryColor: z.string().default("#111214"),
  secondaryColor: z.string().default("#D94E28"),
  fontFamily: z.string().default("Inter, system-ui, -apple-system, sans-serif"),
});
export type BrandStyle = z.infer<typeof BrandStyleSchema>;

/**
 * Canonical immutable render manifest produced by FastAPI and executed by Remotion.
 */
export const RenderManifestSchema = z.object({
  jobId: z.string(),
  workspaceId: z.string(),
  brandId: z.string(),
  productId: z.string().optional(),
  creativeBriefId: z.string().optional(),
  variationId: z.string().optional(),
  approvalItemId: z.string().optional(),
  aspectRatio: AspectRatioSchema,
  outputWidth: z.number().int().positive().optional(),
  outputHeight: z.number().int().positive().optional(),
  fps: z.number().int().min(15).max(60).default(30),
  sourceDemo: z.object({
    assetId: z.string().optional(),
    objectKey: z.string(),
    /** Resolved local file path or signed HTTP URL injected only by worker at render time. */
    videoSrc: z.string().optional(),
    durationMs: z.number().int().positive(),
    sha256Checksum: z.string().min(1),
    preserveOriginalAudio: z.boolean().default(true),
    fitMode: z.enum(["cover", "contain"]).default("cover"),
    trimStartMs: z.number().int().nonnegative().default(0),
    trimEndMs: z.number().int().positive().optional(),
  }),
  brandStyle: BrandStyleSchema.default({
    name: "FrameTest AI",
    primaryColor: "#111214",
    secondaryColor: "#D94E28",
    fontFamily: "Inter, system-ui, -apple-system, sans-serif",
  }),
  openingHook: OpeningHookSpecSchema,
  captions: z.array(CaptionCueSchema).default([]),
  cta: CtaOverlaySpecSchema,
});

export type RenderManifest = z.infer<typeof RenderManifestSchema>;
