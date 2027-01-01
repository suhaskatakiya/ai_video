import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

import type { AspectRatio, BrandStyle, CaptionCue } from "../types/manifest";
import { ASPECT_RATIO_PRESETS } from "../utils/aspectRatios";

interface CaptionOverlayLayerProps {
  captions: CaptionCue[];
  totalDurationMs: number;
  brandStyle: BrandStyle;
  aspectRatio: AspectRatio;
}

/**
 * Layer C — Synchronized, Safe-Area-Aware Caption Overlay.
 * Reserves vertical separation above the closing CTA pill and scales font size
 * dynamically for longer captions so copy never overflows the frame.
 */
export const CaptionOverlayLayer: React.FC<CaptionOverlayLayerProps> = ({
  captions,
  totalDurationMs,
  brandStyle,
  aspectRatio,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentMs = (frame / fps) * 1000;
  const preset = ASPECT_RATIO_PRESETS[aspectRatio];

  const activeCue = captions.find((cue) => {
    const start = Math.max(0, cue.startMs);
    const end = Math.min(totalDurationMs, cue.endMs);
    return end > start && currentMs >= start && currentMs < end;
  });

  if (!activeCue) {
    return null;
  }

  const cueStartFrame = Math.round((Math.max(0, activeCue.startMs) / 1000) * fps);
  const fadeIn = interpolate(frame, [cueStartFrame, cueStartFrame + Math.round(fps * 0.14)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const baseFont = aspectRatio === "16:9" ? 38 : aspectRatio === "1:1" ? 36 : 40;
  const charLen = activeCue.text.length;
  const fontSize =
    charLen > 95 ? Math.round(baseFont * 0.72) : charLen > 65 ? Math.round(baseFont * 0.84) : baseFont;
  // Keeps captions clearly above CTA pill (which sits at ~0.45 * safeAreaBottomPx)
  const bottomOffset =
    aspectRatio === "9:16"
      ? Math.round(preset.safeAreaBottomPx * 1.15)
      : Math.max(150, Math.round(preset.safeAreaBottomPx * 1.35));

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        justifyContent: "flex-end",
        alignItems: "center",
        paddingBottom: bottomOffset,
        paddingLeft: 56,
        paddingRight: 56,
      }}
    >
      <div
        style={{
          opacity: fadeIn,
          maxWidth: "88%",
          backgroundColor: "rgba(17, 18, 20, 0.86)",
          color: "#FFFFFF",
          borderRadius: 14,
          padding: "14px 26px",
          fontFamily: brandStyle.fontFamily,
          fontSize,
          fontWeight: activeCue.emphasize ? 700 : 600,
          lineHeight: 1.26,
          textAlign: "center",
          overflowWrap: "break-word",
          wordBreak: "break-word",
          boxShadow: "0 10px 28px rgba(0, 0, 0, 0.35)",
          border: "1px solid rgba(255, 255, 255, 0.14)",
        }}
      >
        {activeCue.text}
      </div>
    </AbsoluteFill>
  );
};
