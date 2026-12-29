import type { AspectRatio } from "../types/manifest";

export interface AspectRatioPreset {
  ratio: AspectRatio;
  label: string;
  width: number;
  height: number;
  recommendedPlacements: string[];
  safeAreaTopPx: number;
  safeAreaBottomPx: number;
}

export const ASPECT_RATIO_PRESETS: Record<AspectRatio, AspectRatioPreset> = {
  "9:16": {
    ratio: "9:16",
    label: "Vertical (Reels / TikTok / Shorts)",
    width: 1080,
    height: 1920,
    recommendedPlacements: ["Instagram Reels", "TikTok", "YouTube Shorts"],
    safeAreaTopPx: 180,
    safeAreaBottomPx: 320,
  },
  "4:5": {
    ratio: "4:5",
    label: "Portrait Feed (Meta / Pinterest)",
    width: 1080,
    height: 1350,
    recommendedPlacements: ["Instagram Feed", "Facebook Feed"],
    safeAreaTopPx: 80,
    safeAreaBottomPx: 120,
  },
  "1:1": {
    ratio: "1:1",
    label: "Square (Universal Social)",
    width: 1080,
    height: 1080,
    recommendedPlacements: ["Instagram Carousel", "Meta Feed", "Web Embed"],
    safeAreaTopPx: 64,
    safeAreaBottomPx: 96,
  },
  "16:9": {
    ratio: "16:9",
    label: "Landscape (YouTube / Landing Page)",
    width: 1920,
    height: 1080,
    recommendedPlacements: ["YouTube In-Stream", "Product Detail Page"],
    safeAreaTopPx: 64,
    safeAreaBottomPx: 96,
  },
};

export function msToFrames(durationMs: number, fps: number): number {
  return Math.max(1, Math.round((durationMs / 1000) * fps));
}
