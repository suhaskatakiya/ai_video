# FrameTest AI — Export & Usage Ledger System (Phase 6)

## 1. Commercial Quota Rules

| Plan | Monthly Captioned MP4 Exports | Enforcement |
| --- | --- | --- |
| **Starter** (`starter`) | `12` per calendar month (`YYYY-MM` UTC) | Hard backend cap (`402 quota_exceeded`) |
| **Agency** (`agency`) | Unlimited (`null` in billing catalog) | Tracked in ledger, no cap enforced |

## 2. Append-Only Double-Entry Ledger (`usage_ledger_entries`)

FrameTest AI **never** updates or deletes historical usage rows. Every export quota change appends an immutable row to `usage_ledger_entries`:

| `usage_type` | `quantity` | When Written |
| --- | --- | --- |
| `captioned_export_reserved` | `+1` | Atomically when `POST /api/v1/renders` creates a queued job (after locking the workspace row with `SELECT ... FOR UPDATE`). |
| `captioned_export_committed` | `0` | When the worker verifies the uploaded MP4 in object storage and commits the `ExportRecord`. Net usage stays `+1`. |
| `captioned_export_released` | `-1` | When a job **fails** or is **cancelled** while holding an active reservation. Net usage returns to `0`. |

Monthly net usage is computed directly as:
```sql
SELECT COALESCE(SUM(quantity), 0)
FROM usage_ledger_entries
WHERE workspace_id = :workspace_id
  AND billing_period_month = :month;
```

## 3. Concurrency, Idempotency & Retries

- **Concurrent submissions:** `VideoRenderingService.create_render_job` acquires `SELECT ... FROM workspaces WHERE id = :id FOR UPDATE` before counting net monthly usage and inserting the reservation. Parallel requests serialize safely so Starter workspaces can never exceed 12 exports.
- **Idempotency keys:** Supplying `idempotency_key` returns the existing `render_jobs` record immediately without creating a duplicate job or consuming a second quota unit.
- **Retries (`POST /api/v1/renders/{job_id}/retry`):** Only `failed` jobs can be retried. The service checks `_has_active_reservation(render_job_id)`:
  - If the prior failure already released the unit (`net == 0`), retrying re-reserves **1** unit (checking quota first).
  - If a reservation is still active (`net > 0`), retrying does **not** double-charge.

## 4. Export Records & Secure Delivery

Completed renders produce:
1. A tenant-scoped `MediaAsset` (`media_type = "exported_video"`, random UUID object key, SHA-256 checksum, width, height, duration).
2. An `ExportRecord` linking `workspace_id`, `brand_id`, `product_id`, `creative_brief_id`, `variation_id`, `approval_item_id`, `source_media_id`, `render_job_id`, and `output_media_id`.
3. Short-lived presigned GET URLs via `GET /api/v1/exports/{export_id}/download` (and preview URLs inside `GET /api/v1/exports`). Permanent public bucket URLs are never exposed, and FastAPI never proxies large MP4 bytes.
4. Live dashboard metrics via `GET /api/v1/exports/stats` and quota readout via `GET /api/v1/renders/quota`.
