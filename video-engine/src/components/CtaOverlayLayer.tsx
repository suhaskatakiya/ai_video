import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

import type { AspectRatio, BrandStyle, CtaOverlaySpec } from "../types/manifest";
import { ASPECT_RATIO_PRESETS } from "../utils/aspectRatios";

interface CtaOverlayLayerProps {
  spec: CtaOverlaySpec;
  brandStyle: BrandStyle;
  aspectRatio: AspectRatio;
}

/**
 * Layer D — Approved Closing Call-to-Action Overlay.
 * Displays strictly the approved CTA label styled with the brand's colors.
 */
export const CtaOverlayLayer: React.FC<CtaOverlayLayerProps> = ({
  spec,
  brandStyle,
  aspectRatio,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const preset = ASPECT_RATIO_PRESETS[aspectRatio];

  const pop = spring({
    frame,
    fps,
    config: { damping: 18, stiffness: 180, mass: 0.65 },
  });

  const accentColor = spec.accentHex || brandStyle.secondaryColor;
  const fontSize = aspectRatio === "16:9" ? 42 : 44;
  const bottomOffset =
    spec.position === "bottom" ? Math.round(preset.safeAreaBottomPx * 0.55) : undefined;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        justifyContent: spec.position === "center" ? "center" : "flex-end",
        alignItems: "center",
        paddingBottom: bottomOffset,
        paddingLeft: 56,
        paddingRight: 56,
      }}
    >
      <div
        style={{
          opacity: pop,
          transform: `scale(${interpolate(pop, [0, 1], [0.92, 1])})`,
          backgroundColor: accentColor,
          color: spec.textHex || "#FFFFFF",
          borderRadius: 999,
          padding: "20px 44px",
          fontFamily: brandStyle.fontFamily,
          fontSize,
          fontWeight: 700,
          letterSpacing: "-0.015em",
          textAlign: "center",
          boxShadow: "0 18px 42px rgba(0, 0, 0, 0.36)",
        }}
      >
        {spec.label}
      </div>
      {spec.destinationHint ? (
        <div
          style={{
            marginTop: 12,
            opacity: pop,
            fontFamily: brandStyle.fontFamily,
            fontSize: 22,
            fontWeight: 500,
            color: "#FAF9F6",
            textShadow: "0 2px 8px rgba(0, 0, 0, 0.65)",
          }}
        >
          {spec.destinationHint}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
