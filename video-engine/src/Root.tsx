import React from "react";
import { Composition } from "remotion";

import {
  buildCompositionTimelinePlan,
  ProductAdVariation,
} from "./compositions/ProductAdVariation";
import { RenderManifestSchema, type RenderManifest } from "./types/manifest";
import { ASPECT_RATIO_PRESETS } from "./utils/aspectRatios";

const DEFAULT_MANIFEST: RenderManifest = {
  jobId: "preview-default",
  workspaceId: "00000000-0000-0000-0000-000000000000",
  brandId: "00000000-0000-0000-0000-000000000000",
  aspectRatio: "9:16",
  fps: 30,
  sourceDemo: {
    objectKey: "preview/placeholder.mp4",
    durationMs: 6000,
    sha256Checksum: "0".repeat(64),
    preserveOriginalAudio: true,
    fitMode: "cover",
    trimStartMs: 0,
  },
  brandStyle: {
    name: "FrameTest AI",
    primaryColor: "#111214",
    secondaryColor: "#D94E28",
    fontFamily: "Inter, system-ui, -apple-system, sans-serif",
  },
  openingHook: {
    variantId: "preview-v1",
    durationMs: 2500,
    headline: "Authentic product demo preview",
    position: "top",
    backgroundHex: "#111214",
    textHex: "#FAF9F6",
  },
  captions: [
    {
      id: "cap-1",
      startMs: 0,
      endMs: 3000,
      text: "Original footage preserved frame-for-frame.",
      emphasize: false,
    },
  ],
  cta: {
    durationMs: 2000,
    label: "Shop now",
    position: "bottom",
    accentHex: "#D94E28",
    textHex: "#FFFFFF",
  },
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ProductAdVariation"
      component={ProductAdVariation as unknown as React.FC<Record<string, unknown>>}
      durationInFrames={180}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{ manifest: DEFAULT_MANIFEST }}
      calculateMetadata={({ props }) => {
        const parsed = RenderManifestSchema.parse(
          (props as { manifest?: RenderManifest }).manifest ?? DEFAULT_MANIFEST
        );
        const timeline = buildCompositionTimelinePlan(parsed);
        const preset = ASPECT_RATIO_PRESETS[parsed.aspectRatio];
        return {
          durationInFrames: timeline.totalFrames,
          fps: timeline.fps,
          width: parsed.outputWidth ?? preset.width,
          height: parsed.outputHeight ?? preset.height,
          props: { manifest: parsed },
        };
      }}
    />
  );
};
