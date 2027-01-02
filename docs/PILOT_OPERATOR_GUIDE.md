# FrameTest AI — Pilot Operator Guide (Phase 10)

Quick runbook for onboarding and supporting the first 3–10 pilot homeware brands.

## 1. Before Inviting a Founder
1. Confirm `/api/v1/health/ready` reports `production_ready: true` and `postgresql.state == "reachable"`.
2. Confirm `gemini_ai`, `object_storage_s3`, and `stripe_billing` are `configured` (or inform pilot users explicitly if billing is manually managed during early beta).
3. Confirm at least one `worker` container is running and polling PostgreSQL.

## 2. Pilot Founder Flow
1. Founder registers at `/register` → lands on `/dashboard` showing **Launch Checklist (`1 / 9 completed`)**.
2. Brand setup (`/brands/new`) → upload colors, tone, and prohibited claims (e.g. `Unbreakable`, `Medical grade`).
3. Product catalog (`/products`) → add SKU + **verified facts** + **approved claims** (required before AI generation).
4. Upload real smartphone product demo MP4 (`/library`) with usage-rights confirmation.
5. Creative brief (`/projects`) → generate 3 variations, review claim validator badges (`passed` / `warnings` / `blocked`).
6. Submit variation to Approvals (`/approvals`) → complete 6-point human authenticity checklist → Approve.
7. Queue MP4 render (`9:16`, `4:5`, `1:1`, or `16:9`) → monitor progress in `/library` → preview & download MP4 (advances checklist to `9 / 9`).
8. After running ads, export Meta Ads Manager CSV → import & explicitly map ads in `/analytics`.
9. Collect structured feedback via **Share Pilot Feedback** on `/dashboard`.

## 3. Common Support Recovery Actions
- **Render stuck in `processing`:** Automatically reclaimed after `RENDER_STALE_LOCK_SECONDS` (default 15 min) once worker restarts.
- **Render failed:** Quota reservation is automatically released (`-1` ledger row). Founder can click **Retry** safely without double-charging.
- **Approved variation needs copy edits:** Edited variations invalidate the SHA-256 fingerprint (`409 reapproval_required`) and must be re-approved before rendering.
- **Failed Stripe payment:** `past_due` keeps data intact with a grace-period banner; `canceled` reverts limits to Starter without deleting customer data.
