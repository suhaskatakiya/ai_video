# FrameTest AI — Video Rendering Architecture (Phase 6)

This document explains how FrameTest AI converts an **approved** creative variation and an **immutable merchant product demonstration video** into a captioned H.264/AAC MP4 using Remotion and FFmpeg.

## 1. Core Authenticity Guarantee

FrameTest AI **never** generates fake product footage, fabricates visual effects, or alters the sequence of the merchant's product demonstration. Every render combines four isolated React/Remotion layers inside `video-engine/src/compositions/ProductAdVariation.tsx`:

| Layer | Component | Responsibility |
| --- | --- | --- |
| **Layer A** | `OpeningHookLayer.tsx` | Animated, readable opening headline positioned outside the core product focal region. |
| **Layer B** | `AuthenticDemoLayer.tsx` | `<OffthreadVideo>` rendering the original uploaded product demo footage verbatim with intentional `cover`/`contain` fit (zero stretching/distortion). |
| **Layer C** | `CaptionOverlayLayer.tsx` | Synchronized, clamped, high-contrast captions derived exclusively from the approved `caption_sequence`. |
| **Layer D** | `CtaOverlayLayer.tsx` | Closing call-to-action pill styled with the brand's colors and approved CTA text. |

## 2. Supported Output Aspect Ratios

Exact output dimensions enforced by both `ASPECT_RATIO_DIMENSIONS` (backend) and `video-engine/src/utils/aspectRatios.ts` (renderer):

| Aspect Ratio | Output Resolution | Primary Placement |
| --- | --- | --- |
| `9:16` | `1080 × 1920` | Vertical video (Reels, TikTok, Shorts) |
| `4:5` | `1080 × 1350` | Portrait social feed |
| `1:1` | `1080 × 1080` | Square feed |
| `16:9` | `1920 × 1080` | Landscape web / YouTube |

All outputs encode as:
- **Container:** MP4 (`h264` + `aac` where audio exists)
- **Pixel format:** `yuv420p` for universal browser/mobile playback
- **Quality:** CRF `20`, default `30` FPS

## 3. Approval Gate & Immutable Render Manifest

Before any render job is created (`POST /api/v1/renders`), `VideoRenderingService` enforces a strict backend security gate:

1. Loads the `ApprovalItem` scoped strictly to `workspace_id` (`404` if missing or cross-tenant).
2. Requires `approval_item.state == "approved"` (`400 approval_required` otherwise).
3. Verifies `approval_item.variation_id == payload.variation_id` (`400 variation_mismatch`).
4. Confirms `approval_history_events` contains an authoritative `approved` or `approved_with_override` event.
5. Recomputes `compute_variation_creative_fingerprint(variation)` (SHA-256 over hook, captions, CTA, claims used, creative angle) and rejects with `409 reapproval_required` if the approved creative was modified after approval.
6. Validates the source `MediaAsset` belongs to the same workspace, brand, and product, has `media_type == "product_demo_video"`, `upload_status == "uploaded"`, and a recorded `sha256_checksum`.

Client-supplied claims, captions, approval statuses, or media paths are **never** accepted. The backend constructs an immutable JSON snapshot (`render_jobs.render_manifest`) containing:
- `jobId`, `workspaceId`, `brandId`, `productId`, `creativeBriefId`, `variationId`, `approvalItemId`
- `creativeFingerprint`
- `aspectRatio`, `outputWidth`, `outputHeight`, `fps`
- `sourceDemo` (`assetId`, `objectKey`, `durationMs`, `sha256Checksum`, `preserveOriginalAudio`, `fitMode`)
- `brandStyle` (`name`, `primaryColor`, `secondaryColor`, `fontFamily`)
- `openingHook`, `captions`, `cta`

The Remotion CLI (`video-engine/src/render.ts`) re-validates the manifest with Zod (`RenderManifestSchema`) before bundling or rendering.

## 4. End-to-End Execution Pipeline

```mermaid
flowchart LR
    API["POST /api/v1/renders"] --> Gate["Approval & Fingerprint Gate"]
    Gate --> Quota["Row-Locked Quota Check + Ledger Reserve (+1)"]
    Quota --> Job["Insert render_jobs (status=queued, immutable manifest)"]
    Worker["Render Worker (python -m app.modules.video_rendering.worker)"] -->|"SELECT ... FOR UPDATE SKIP LOCKED"| Job
    Worker --> S3Down["Download Source Demo + Verify SHA-256"]
    S3Down --> Remotion["Remotion Bundler + Chrome + FFmpeg (H.264/AAC)"]
    Remotion --> Probe["FFprobe Verification (dims, codec, duration)"]
    Probe --> S3Up["Upload MP4 to Tenant-Scoped S3 Key + Verify SHA-256"]
    S3Up --> Commit["TX: MediaAsset + ExportRecord + Ledger Commit (0) + Job Completed"]
```

## 5. Local File Serving & Security

Because Remotion's headless Chrome cannot reliably load arbitrary `file://` URLs with byte-range seeking, `video-engine/src/render.ts` starts an **ephemeral loopback-only HTTP server** (`127.0.0.1`, random port, single allowed file token path) supporting `206 Partial Content` range requests for the duration of the render and closes it in a `finally` block. No directory traversal is possible because the server serves only the exact resolved `sourceDemo.videoSrc` path.
