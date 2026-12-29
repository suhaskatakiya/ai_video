# FrameTest AI — Video Engine Architecture

> **Phase 1 Status:** Contracts and blueprints only (`video-engine/`). No rendering or FFmpeg transcoding executes yet. Full Remotion rendering activates in **Phase 6**.

## 1. Design Goals

The video engine converts an approved `RenderManifest` into a platform-ready captioned MP4 while upholding FrameTest AI's authenticity guarantee:

1. **Preserve original product footage** — Source demonstration video is fetched by S3 object key, verified against its recorded SHA-256 checksum, and played verbatim without generative manipulation.
2. **Swap opening hooks** — A modular opening hook sequence (text/motion card or clean overlay) introduces each test angle.
3. **Add synchronized captions** — Word- or phrase-level cues aligned to original demo audio, placed inside placement-specific safe areas.
4. **Add CTA overlays** — Brand-styled closing call-to-action card referencing verified offers only.
5. **Support multiple aspect ratios** — Shared composition parameterized by `9:16`, `4:5`, `1:1`, and `16:9` presets.
6. **Export reliable MP4 files** — H.264 video (`yuv420p`), AAC audio, web-optimized (`+faststart`), normalized loudness.

---

## 2. Planned Rendering Pipeline (Phase 6)

```mermaid
flowchart TD
    Job["1. FastAPI creates RenderJob + RenderManifest"] --> Queue["2. Background Worker dequeues job"]
    Queue --> Fetch["3. Fetch source demo from S3 & verify SHA-256"]
    Fetch --> Remotion["4. Remotion renders ProductAdVariation composition"]
    Remotion --> FFmpeg["5. FFmpeg final pass (H.264 yuv420p, AAC, loudnorm, faststart)"]
    FFmpeg --> Upload["6. Upload MP4 & optional SRT sidecar to S3"]
    Upload --> Callback["7. Signed webhook updates RenderJob + ExportRecord"]
```

---

## 3. Composition Layer Stack

| Layer | Planned Component | Responsibility |
| --- | --- | --- |
| 1 | `OpeningHookLayer.tsx` | Renders `openingHook.headline` / `subheadline` for `durationMs` (default 3s). |
| 2 | `AuthenticDemoLayer.tsx` | Plays original footage via Remotion `<OffthreadVideo>` with non-destructive trim only and original audio preserved. |
| 3 | `CaptionOverlayLayer.tsx` | Renders `CaptionCue[]` inside aspect-ratio safe areas (avoiding TikTok/Reels UI overlays). |
| 4 | `CtaOverlayLayer.tsx` | Displays `cta.label` and optional destination hint at the tail using brand accent color. |

---

## 4. Aspect Ratio Presets (`src/utils/aspectRatios.ts`)

| Ratio | Dimensions | Primary Placements | Safe Top / Bottom |
| --- | --- | --- | --- |
| `9:16` | `1080 × 1920` | Reels, TikTok, Shorts | `180px` / `320px` |
| `4:5` | `1080 × 1350` | Meta & Pinterest Feed | `80px` / `120px` |
| `1:1` | `1080 × 1080` | Square Social & Web | `64px` / `96px` |
| `16:9` | `1920 × 1080` | YouTube & PDP Embeds | `64px` / `96px` |

---

## 5. FFmpeg Requirements (Phase 6)

- FFmpeg is **not currently installed** in this development environment's `PATH`.
- In Phase 6, FFmpeg will handle:
  - Input video probing (`ffprobe` for duration, FPS, resolution, audio track validation)
  - Final MP4 remuxing (`-c:v libx264 -pix_fmt yuv420p -crf 20 -movflags +faststart`)
  - Audio loudness normalization (`-af loudnorm=I=-16:TP=-1.5:LRA=11`)
  - Thumbnail frame extraction for the Video Library UI
