import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

import type { AspectRatio, BrandStyle, OpeningHookSpec } from "../types/manifest";
import { ASPECT_RATIO_PRESETS } from "../utils/aspectRatios";

interface OpeningHookLayerProps {
  spec: OpeningHookSpec;
  brandStyle: BrandStyle;
  aspectRatio: AspectRatio;
}

/**
 * Layer A — Approved Opening Hook Overlay.
 * Scales typography automatically for longer copy and wraps safely inside
 * safe-area margins so central product demonstration footage stays visible.
 */
export const OpeningHookLayer: React.FC<OpeningHookLayerProps> = ({
  spec,
  brandStyle,
  aspectRatio,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const preset = ASPECT_RATIO_PRESETS[aspectRatio];

  const entrance = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 160, mass: 0.7 },
  });

  const fadeOut = interpolate(
    frame,
    [Math.max(1, durationInFrames - Math.round(fps * 0.35)), durationInFrames],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const isPortrait = aspectRatio === "9:16" || aspectRatio === "4:5";
  const baseFont = aspectRatio === "16:9" ? 48 : aspectRatio === "1:1" ? 44 : 50;
  const charLen = spec.headline.length;
  const fontSize =
    charLen > 90 ? Math.round(baseFont * 0.72) : charLen > 60 ? Math.round(baseFont * 0.84) : baseFont;
  const sidePadding = isPortrait ? 60 : 84;
  const topOffset = spec.position === "top" ? Math.round(preset.safeAreaTopPx * 0.6) : undefined;
  const bottomOffset =
    spec.position === "center-lower" ? Math.round(preset.safeAreaBottomPx * 1.1) : undefined;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        justifyContent: spec.position === "top" ? "flex-start" : "flex-end",
        alignItems: "center",
        paddingTop: topOffset,
        paddingBottom: bottomOffset,
        paddingLeft: sidePadding,
        paddingRight: sidePadding,
      }}
    >
      <div
        style={{
          opacity: entrance * fadeOut,
          transform: `translateY(${interpolate(entrance, [0, 1], [-18, 0])}px)`,
          maxWidth: "88%",
          backgroundColor: `${spec.backgroundHex || brandStyle.primaryColor}E6`,
          borderLeft: `6px solid ${brandStyle.secondaryColor}`,
          borderRadius: 18,
          padding: "20px 28px",
          boxShadow: "0 18px 40px rgba(0, 0, 0, 0.32)",
        }}
      >
        <div
          style={{
            fontFamily: brandStyle.fontFamily,
            fontSize,
            fontWeight: 700,
            lineHeight: 1.16,
            color: spec.textHex,
            letterSpacing: "-0.02em",
            textAlign: "left",
            overflowWrap: "break-word",
            wordBreak: "break-word",
          }}
        >
          {spec.headline}
        </div>
        {spec.subheadline ? (
          <div
            style={{
              marginTop: 10,
              fontFamily: brandStyle.fontFamily,
              fontSize: Math.round(fontSize * 0.44),
              fontWeight: 500,
              color: "rgba(250, 249, 246, 0.86)",
              overflowWrap: "break-word",
            }}
          >
            {spec.subheadline}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
