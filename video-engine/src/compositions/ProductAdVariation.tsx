import React from "react";
import { AbsoluteFill, Sequence } from "remotion";

import { AuthenticDemoLayer } from "../components/AuthenticDemoLayer";
import { CaptionOverlayLayer } from "../components/CaptionOverlayLayer";
import { CtaOverlayLayer } from "../components/CtaOverlayLayer";
import { OpeningHookLayer } from "../components/OpeningHookLayer";
import type { RenderManifest } from "../types/manifest";
import { ASPECT_RATIO_PRESETS, msToFrames } from "../utils/aspectRatios";

export interface CompositionTimelinePlan {
  width: number;
  height: number;
  fps: number;
  totalFrames: number;
  demoDurationMs: number;
  hookFrames: { start: number; duration: number };
  demoFrames: { start: number; duration: number; preserveOriginalAudio: boolean };
  ctaFrames: { start: number; duration: number };
}

/**
 * Computes exact frame timeline so overlays layer over the authentic demo
 * without shortening, mutating, or dropping product demonstration footage.
 */
export function buildCompositionTimelinePlan(manifest: RenderManifest): CompositionTimelinePlan {
  const preset = ASPECT_RATIO_PRESETS[manifest.aspectRatio];
  const trimStart = manifest.sourceDemo.trimStartMs;
  const trimEnd = manifest.sourceDemo.trimEndMs ?? manifest.sourceDemo.durationMs;
  const demoDurationMs = Math.max(500, trimEnd - trimStart);
  const demoDurationFrames = msToFrames(demoDurationMs, manifest.fps);

  const clampedHookMs = Math.min(manifest.openingHook.durationMs, demoDurationMs);
  const hookDurationFrames = Math.min(
    demoDurationFrames,
    msToFrames(clampedHookMs, manifest.fps)
  );

  const clampedCtaMs = Math.min(manifest.cta.durationMs, demoDurationMs);
  const ctaDurationFrames = Math.min(
    demoDurationFrames,
    msToFrames(clampedCtaMs, manifest.fps)
  );
  const ctaStartFrame = Math.max(0, demoDurationFrames - ctaDurationFrames);

  return {
    width: manifest.outputWidth ?? preset.width,
    height: manifest.outputHeight ?? preset.height,
    fps: manifest.fps,
    totalFrames: demoDurationFrames,
    demoDurationMs,
    hookFrames: { start: 0, duration: hookDurationFrames },
    demoFrames: {
      start: 0,
      duration: demoDurationFrames,
      preserveOriginalAudio: manifest.sourceDemo.preserveOriginalAudio,
    },
    ctaFrames: { start: ctaStartFrame, duration: ctaDurationFrames },
  };
}

/**
 * Reusable FrameTest AI composition layering approved creative overlays on top of
 * the merchant's original, unaltered product demonstration clip.
 */
export const ProductAdVariation: React.FC<{ manifest: RenderManifest }> = ({ manifest }) => {
  const timeline = buildCompositionTimelinePlan(manifest);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0D0E10" }}>
      {/* Layer B: Original immutable product demonstration footage */}
      <Sequence from={timeline.demoFrames.start} durationInFrames={timeline.demoFrames.duration}>
        <AuthenticDemoLayer sourceDemo={manifest.sourceDemo} fps={timeline.fps} />
      </Sequence>

      {/* Layer A: Approved opening hook overlay */}
      <Sequence from={timeline.hookFrames.start} durationInFrames={timeline.hookFrames.duration}>
        <OpeningHookLayer
          spec={manifest.openingHook}
          brandStyle={manifest.brandStyle}
          aspectRatio={manifest.aspectRatio}
        />
      </Sequence>

      {/* Layer C: Timed safe-area-aware captions */}
      <Sequence from={0} durationInFrames={timeline.totalFrames}>
        <CaptionOverlayLayer
          captions={manifest.captions}
          totalDurationMs={timeline.demoDurationMs}
          brandStyle={manifest.brandStyle}
          aspectRatio={manifest.aspectRatio}
        />
      </Sequence>

      {/* Layer D: Approved closing CTA overlay */}
      <Sequence from={timeline.ctaFrames.start} durationInFrames={timeline.ctaFrames.duration}>
        <CtaOverlayLayer
          spec={manifest.cta}
          brandStyle={manifest.brandStyle}
          aspectRatio={manifest.aspectRatio}
        />
      </Sequence>
    </AbsoluteFill>
  );
};
