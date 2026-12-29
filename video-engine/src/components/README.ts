/**
 * Layer blueprint documentation for Phase 6 Remotion components.
 *
 * Planned components in this directory:
 * - OpeningHookLayer.tsx     -> Renders the selected opening hook text/motion card.
 * - AuthenticDemoLayer.tsx   -> Plays original S3 footage verbatim via <OffthreadVideo>.
 * - CaptionOverlayLayer.tsx  -> Displays synchronized, safe-area-aware caption cues.
 * - CtaOverlayLayer.tsx      -> Renders the closing CTA card with brand accent tokens.
 */
export const PLANNED_VIDEO_LAYERS = [
  "OpeningHookLayer",
  "AuthenticDemoLayer",
  "CaptionOverlayLayer",
  "CtaOverlayLayer",
] as const;
