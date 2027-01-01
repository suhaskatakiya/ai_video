# FrameTest AI — End-to-End Test Report (Phase 8)

## 1. Complete 17-Step Customer Journey (`test_e2e_customer_journey.py`)

Verified against **real PostgreSQL 17.4** (`frametest_ai_test`) with `InMemoryStorageAdapter`, `DeterministicMockCreativeProvider`, and `_DeterministicJourneyRunner` (clearly marked test fixtures — live cloud S3/Gemini/Stripe credentials are unavailable locally):

1. Register new user (`201 Created`, Argon2id, `HttpOnly` + CSRF cookies)
2. Create isolated workspace (`201 Created`, `OWNER` role)
3. Create brand (`Kestrel Homeware`, colors & prohibited claims)
4. Add product (`Borosilicate Pour-Over Carafe`, verified facts & approved claims)
5. Presigned upload init → direct storage write → SHA-256 complete (`200 OK`)
6. Create creative brief linked to demo asset (`201 Created`)
7. Generate 3 ad variations (`200 OK`)
8. Inspect claim validation statuses (`passed`/`warning`/`blocked`)
9. Submit variation 1 to approval queue (`201 Created`)
10. Complete 6-point human authenticity checklist
11. Approve variation (`state == "approved"`, audit event + fingerprint stored)
12. Queue render job (`9:16`) & execute via PostgreSQL `FOR UPDATE SKIP LOCKED` worker
13. List completed export & generate presigned `.mp4` download URL
14. Preview & import Meta Ads Manager CSV (`3` rows imported, `0` errors)
15. Map external Ad IDs (`ad_a`, `ad_b`, `ad_c`) explicitly to variations & export
16. View creative comparison & evidence-based insights (`higher_ctr`, `insufficient_impressions`)
17. Read Billing summary reflecting live Starter usage (`1` brand, `1` brief, `1` queue, `1/12` exports)
18. **Integrity guards verified:** Deleting referenced demo asset, brief, product, or brand returns `409 Conflict` and preserves the original footage in storage.

## 2. Real Multi-Format Remotion Rendering Verification

Executed via `RemotionRenderRunner` (`video-engine/src/render.ts` + Google Chrome + Remotion bundled FFmpeg/FFprobe) in `scratch/phase8_render_matrix.py`:

| Test Case | Source | Output Target | Fit Mode | Audio | Result |
| --- | --- | --- | --- | --- | --- |
| `portrait_audio_to_9x16` | `360×640`, 2s, AAC | `1080×1920` (`9:16`) | `cover` | `aac` | **PASS** — `2.048s`, `221,541 B`, SHA-256 `b882c1fb…ea4c88` |
| `portrait_audio_to_16x9_contain` | `360×640`, 2s, AAC | `1920×1080` (`16:9`) | `contain` | `aac` | **PASS** — `2.048s`, `202,673 B`, SHA-256 `86f96254…817a00` |
| `landscape_audio_to_1x1` | `640×360`, 3s, AAC | `1080×1080` (`1:1`) | `cover` | `aac` | **PASS** — `3.051s`, `264,183 B`, SHA-256 `92ed20f7…9697e7b` |
| `square_silent_to_4x5` | `480×480`, 2s, silent | `1080×1350` (`4:5`) | `cover` | `aac` | **PASS** — `2.048s`, `209,848 B`, SHA-256 `a6a7e494…c66d10` |
| `corrupt_mp4` | Invalid bytes | `1080×1920` | `cover` | none | **PASS** — rejected cleanly (`remotion_render_failed`, no MP4 emitted) |

## 3. External & Infrastructure Verification Scope

- **Tested locally on real services:** PostgreSQL 17.4, Alembic migrations (`0001`–`0006` + downgrade/upgrade), FastAPI HTTP layer, Next.js 15 standalone build, Remotion + Chrome + FFmpeg/FFprobe.
- **Tested with deterministic adapters (NOT live external calls):** S3 object storage, Gemini API, Stripe Checkout/Portal/Webhooks.
- **Not executed locally (tool unavailable):** `docker build` / `docker compose up` (no Docker CLI), Playwright browser automation (no Playwright package installed).
