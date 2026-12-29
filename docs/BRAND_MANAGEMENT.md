# FrameTest AI — Brand Management

## 1. Purpose

The `brands` module manages customer brand identity, visual style tokens (`primary_color`, `secondary_color`), tone of voice, target audience, and advertising claim guardrails (`prohibited_claims`).

## 2. Commercial Tier Rules

| Workspace Plan | Brand Limit | Enforcement |
| --- | --- | --- |
| `starter` | 1 brand per workspace | HTTP `402 quota_exceeded` on second brand |
| `agency` | Multiple brands (`brand_limit: null`) | Unlimited in Phase 3 |

## 3. Data Model (`brands`)

- `id` (`UUID` PK), `workspace_id` (`UUID` FK → `workspaces.id`, `ON DELETE CASCADE`)
- `name`, `slug` (unique per workspace: `uq_brands_workspace_slug`)
- `description`, `website_url` (`http`/`https` validated)
- `logo_asset_id` (`UUID` nullable FK → `media_assets.id`, `ON DELETE SET NULL`)
- `primary_color`, `secondary_color` (`#RRGGBB` hex validated)
- `tone_of_voice`, `target_audience`, `brand_guidelines`
- `prohibited_claims` (`JSONB` array of strings)
- `created_at`, `updated_at` (`TIMESTAMPTZ`)

## 4. API Endpoints

- `POST /api/v1/brands` (`OWNER`/`ADMIN`) — create brand (enforces Starter limit)
- `GET /api/v1/brands` (any member) — returns `{ items, brand_limit, brand_count }`
- `GET /api/v1/brands/{brand_id}` (any member) — `404` for non-members/cross-workspace
- `PATCH /api/v1/brands/{brand_id}` (`OWNER`/`ADMIN`) — verifies `logo_asset_id` belongs to the same brand
- `DELETE /api/v1/brands/{brand_id}` (`OWNER`/`ADMIN`) — **safe deletion**: returns `409 Conflict` if any dependent `products` or `media_assets` exist
