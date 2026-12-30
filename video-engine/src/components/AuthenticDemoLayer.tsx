import React from "react";
import { AbsoluteFill, OffthreadVideo } from "remotion";

import type { RenderManifest } from "../types/manifest";

interface AuthenticDemoLayerProps {
  sourceDemo: RenderManifest["sourceDemo"];
  fps: number;
}

/**
 * Layer B — Immutable Authentic Product Demonstration Footage.
 * Preserves the real source clip sequence and visual content verbatim.
 * Uses intentional object-fit (cover/contain) so footage is never stretched.
 */
export const AuthenticDemoLayer: React.FC<AuthenticDemoLayerProps> = ({ sourceDemo, fps }) => {
  const videoSrc = sourceDemo.videoSrc;
  const startFrom = Math.round((sourceDemo.trimStartMs / 1000) * fps);

  if (!videoSrc) {
    return (
      <AbsoluteFill
        style={{
          backgroundColor: "#18191C",
          justifyContent: "center",
          alignItems: "center",
          color: "#FAF9F6",
          fontFamily: "Inter, system-ui, sans-serif",
          fontSize: 28,
        }}
      >
        Source product demo video URL is missing.
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{ backgroundColor: "#0D0E10" }}>
      <OffthreadVideo
        src={videoSrc}
        startFrom={startFrom}
        muted={!sourceDemo.preserveOriginalAudio}
        style={{
          width: "100%",
          height: "100%",
          objectFit: sourceDemo.fitMode || "cover",
          objectPosition: "center center",
        }}
      />
    </AbsoluteFill>
  );
};
