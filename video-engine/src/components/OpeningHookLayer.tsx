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
 * Positions readable headline copy cleanly inside safe areas without obscuring
 * the central product demonstration subject.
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
  const fontSize = aspectRatio === "16:9" ? 50 : aspectRatio === "1:1" ? 46 : 52;
  const sidePadding = isPortrait ? 64 : 88;
  const topOffset = spec.position === "top" ? Math.round(preset.safeAreaTopPx * 0.65) : undefined;
  const bottomOffset =
    spec.position === "center-lower" ? Math.round(preset.safeAreaBottomPx * 0.85) : undefined;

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
          maxWidth: "92%",
          backgroundColor: `${spec.backgroundHex || brandStyle.primaryColor}E6`,
          borderLeft: `6px solid ${brandStyle.secondaryColor}`,
          borderRadius: 18,
          padding: "22px 30px",
          boxShadow: "0 18px 40px rgba(0, 0, 0, 0.32)",
        }}
      >
        <div
          style={{
            fontFamily: brandStyle.fontFamily,
            fontSize,
            fontWeight: 700,
            lineHeight: 1.15,
            color: spec.textHex,
            letterSpacing: "-0.02em",
            textAlign: "left",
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
            }}
          >
            {spec.subheadline}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
