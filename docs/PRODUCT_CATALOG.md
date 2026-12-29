# FrameTest AI — Product Catalog

## 1. Purpose

The `products` module stores merchant SKUs, structured **verified product facts**, **approved advertising claims**, and **prohibited claims** separately from general descriptions so upcoming Gemini creative generation (Phase 4) never invents capabilities or unsupported claims.

## 2. Authenticity Rules

- `verified_facts` is structured (`{ label, value, source_note }`) and entered explicitly by the merchant.
- `approved_claims` is strictly separate from `description` and `product_url` — website content is **never** automatically promoted to an approved claim.
- Any overlap between `approved_claims` and either the product's or its brand's `prohibited_claims` is rejected with `400 conflicting_claims`.

## 3. Data Model (`products`)

- `id` (`UUID` PK), `workspace_id` (`UUID` FK → `workspaces.id`), `brand_id` (`UUID` FK → `brands.id`, `ON DELETE RESTRICT`)
- `sku` (unique per brand: `uq_products_brand_sku`, case-insensitive check in service)
- `name`, `description`, `product_url` (`http`/`https`), `category`
- `current_price` (`NUMERIC(12,2)`, `>= 0`), `currency` (ISO 4217 3-letter uppercase)
- `verified_facts`, `approved_claims`, `prohibited_claims` (`JSONB`)
- `status` (`draft` | `active` | `archived`)
- `created_at`, `updated_at` (`TIMESTAMPTZ`)

## 4. API Endpoints

- `POST /api/v1/products` (`OWNER`/`ADMIN`/`EDITOR`)
- `GET /api/v1/products?brand_id=&status=&search=` (any member; searches name, SKU, category)
- `GET /api/v1/products/{product_id}` (any member)
- `PATCH /api/v1/products/{product_id}` (`OWNER`/`ADMIN`/`EDITOR`)
- `DELETE /api/v1/products/{product_id}` (`OWNER`/`ADMIN`; blocked with `409` if linked `media_assets` exist)
