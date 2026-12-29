# FrameTest AI — Video Engine (`video-engine/`)

This directory houses the architecture and shared manifest contracts for FrameTest AI's **Remotion + FFmpeg** rendering service.

> **Phase 1 Status:** Architecture and Zod manifest contracts only. No video rendering or FFmpeg transcoding is executed in Phase 1. Actual Remotion composition rendering and MP4 export jobs are scheduled for **Phase 6**.

## Core Architectural Guarantee

1. **Preserve Original Product Footage:** The immutable source demonstration clip is fetched by checksum-verified S3 object key and played verbatim (`<OffthreadVideo>`). No generative alteration is applied to the product demonstration itself.
2. **Swap Opening Hooks:** Different opening hook headlines/motion cards are sequenced ahead of (or layered cleanly over) the opening seconds.
3. **Add Synchronized Captions:** Safe-area-aware captions are overlaid using `CaptionCue[]` timestamps.
4. **Add CTA Overlays:** Brand-styled closing calls-to-action are appended or overlaid at the tail.
5. **Multi-Aspect-Ratio Support:** Presets are defined in `src/utils/aspectRatios.ts` for `9:16`, `4:5`, `1:1`, and `16:9`.
6. **MP4 Delivery:** FFmpeg will finalize H.264/AAC MP4 outputs (`yuv420p`) and loudness normalization in Phase 6.

See [docs/VIDEO_ENGINE_ARCHITECTURE.md](../docs/VIDEO_ENGINE_ARCHITECTURE.md) for the full pipeline design.
