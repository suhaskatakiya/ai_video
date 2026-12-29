/**
 * Remotion rendering configuration blueprint.
 *
 * The `remotion` and `@remotion/cli` packages will be installed in Phase 6
 * along with FFmpeg post-processing. This file documents the intended
 * encoder defaults without introducing fake rendering behavior in Phase 1.
 */
export const REMOTION_CONFIG_BLUEPRINT = {
  codec: "h264",
  pixelFormat: "yuv420p",
  videoImageFormat: "jpeg",
  defaultFps: 30,
  overwriteOutput: true,
  crf: 20,
} as const;
