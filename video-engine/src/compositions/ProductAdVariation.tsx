import type { RenderManifest } from "../types/manifest";
import { ASPECT_RATIO_PRESETS, msToFrames } from "../utils/aspectRatios";

/**
 * Planned composition timeline descriptor.
 *
 * Phase 6 will replace this pure layout calculator with actual Remotion
 * `<Composition>`, `<Sequence>`, and `<OffthreadVideo>` components so the
 * original product demonstration plays unaltered between hook and CTA.
 */
export interface CompositionTimelinePlan {
  width: number;
  height: number;
  fps: number;
  totalFrames: number;
  hookFrames: { start: number; duration: number };
  demoFrames: { start: number; duration: number; preserveOriginalAudio: boolean };
  ctaFrames: { start: number; duration: number };
}

export function buildCompositionTimelinePlan(manifest: RenderManifest): CompositionTimelinePlan {
  const preset = ASPECT_RATIO_PRESETS[manifest.aspectRatio];
  const hookDuration = msToFrames(manifest.openingHook.durationMs, manifest.fps);
  const demoTrimStart = manifest.sourceDemo.trimStartMs;
  const demoTrimEnd = manifest.sourceDemo.trimEndMs ?? manifest.sourceDemo.durationMs;
  const demoDuration = msToFrames(Math.max(1, demoTrimEnd - demoTrimStart), manifest.fps);
  const ctaDuration = msToFrames(manifest.cta.durationMs, manifest.fps);

  return {
    width: preset.width,
    height: preset.height,
    fps: manifest.fps,
    totalFrames: hookDuration + demoDuration + ctaDuration,
    hookFrames: { start: 0, duration: hookDuration },
    demoFrames: {
      start: hookDuration,
      duration: demoDuration,
      preserveOriginalAudio: manifest.sourceDemo.preserveOriginalAudio,
    },
    ctaFrames: { start: hookDuration + demoDuration, duration: ctaDuration },
  };
}
