# FrameTest AI — Review and Authenticity Checklist

## 1. Mandatory 6-Point Human Authenticity Checklist

Before any variation can transition to `approved`, the reviewer must explicitly confirm all six checks (`POST /api/v1/approvals/items/{item_id}/approve`):

1. `product_matches_actual` — Product shown matches the actual product.
2. `claims_supported_by_facts` — Advertising claims are supported by approved facts.
3. `captions_accurate` — Captions accurately represent the demonstration.
4. `no_invented_claims` — No invented certifications, statistics, or guarantees.
5. `brand_tone_respected` — Brand tone and prohibited-claim requirements are respected.
6. `media_rights_confirmed` — Product footage and media usage rights are confirmed.

Omitting any item returns `400 authenticity_checklist_incomplete` listing the missing items. The confirmed snapshot is saved on `approval_items.authenticity_checklist` and in `approval_history_events.metadata_json`.

## 2. Blocked Variation Protection & Authorized Override

Variations marked `blocked` or `insufficient_evidence` by the Phase 4 deterministic claim validator **cannot** be approved normally:

- Standard approve request → `400 blocked_variation_requires_override`.
- Override requires:
  - Reviewer role `OWNER` or `ADMIN` (`EDITOR`/`VIEWER` receive `403`).
  - Explicit `override_blocked: true`.
  - Mandatory `override_reason` (minimum 10 characters).
- Every override is permanently recorded in:
  - `approval_items` (`override_used=true`, `override_reason`, `override_by_user_id`).
  - `review_comments` (`comment_type='override'`).
  - `approval_history_events` (`action='approved_with_override'`, including original validation status & issues).

Validation is never silently bypassed.
