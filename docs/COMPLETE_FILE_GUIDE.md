# FrameTest AI — Complete File Guide

This guide explains the responsibility of every directory and important file in Phase 1.

## Root Files

| Path | Responsibility |
| --- | --- |
| `.gitignore` | Blocks `node_modules`, `.venv`, `.env*` (except `.env.example`), media files, caches, and build artifacts. |
| `.env.example` | Root reference environment template showing all expected configuration keys with blank secret placeholders. |
| `README.md` | Project overview, commercial offer summary, quick-start instructions, and documentation index. |
| `scripts/dev.ps1` | Convenience script launching FastAPI and Next.js in separate PowerShell windows. |
| `scripts/verify.ps1` | Runs backend `pytest`, frontend `typecheck` + `build`, and checks for untracked `.env` files. |

---

## Backend (`backend/`)

| Path | Responsibility |
| --- | --- |
| `.env.example` | Complete backend environment variable template. |
| `requirements.txt` / `requirements-dev.txt` | Runtime and dev/test Python dependency manifests. |
| `pyproject.toml` | Project metadata, `pytest` settings, and `ruff` lint rules. |
| `alembic.ini` & `alembic/env.py` | Alembic migration config reading `DATABASE_URL` dynamically from `app.core.config`. |
| `alembic/script.py.mako` | Migration file template for Phase 2+. |
| `app/main.py` | FastAPI application factory, CORS middleware, request-ID tracing, exception handlers, and `/api/v1` router mounting. |
| `app/core/config.py` | Typed `pydantic-settings` config and honest `integration_status()` reporter. |
| `app/core/logging.py` | Structured text/JSON logging configuration aligned with Uvicorn loggers. |
| `app/core/exceptions.py` | `AppException` hierarchy and centralized JSON error envelope handlers. |
| `app/core/security.py` | Auth principal dataclass and token service protocol (wired in Phase 2). |
| `app/core/storage.py` | Abstract `ObjectStorageProvider` and `S3ObjectStorageAdapter` stub (wired in Phase 3). |
| `app/db/base.py` | SQLAlchemy `Base`, `UUIDPrimaryKeyMixin`, `TimestampMixin`, and `TenantScopedMixin`. |
| `app/db/session.py` | Lazy SQLAlchemy engine & `get_db()` session dependency. |
| `app/api/v1/router.py` | Aggregates health and all 12 domain module routers. |
| `app/api/v1/endpoints/health.py` | `GET /api/v1/health` returning live service status and integration readiness flags. |
| `app/modules/_common.py` | Shared `ModuleStatusResponse` schema for scaffolded modules. |
| `app/modules/auth/` | Authentication routes/contracts (Phase 2). |
| `app/modules/users/` | User profile and membership module (Phase 2). |
| `app/modules/workspaces/` | Multi-tenant workspace boundaries (Phase 2). |
| `app/modules/brands/` | Brand identity, tone-of-voice & claim guardrails (Phase 3). |
| `app/modules/products/` | Product catalog & verified feature facts (Phase 3). |
| `app/modules/assets/` | S3 media metadata & immutable source footage tracking (Phase 3). |
| `app/modules/ai/` | Gemini API adapter interface (`CreativeAIProvider`, `GeminiCreativeAdapter`) (Phase 4). |
| `app/modules/video_rendering/` | `RenderManifest` schema and Remotion orchestration contract (Phase 6). |
| `app/modules/approvals/` | Approval queue workflow (1 Starter / 5 Agency) (Phase 5). |
| `app/modules/exports/` | Captioned MP4 export ledger (12/month Starter) (Phase 6). |
| `app/modules/analytics/` | Creative testing metrics contract (Phase 7). |
| `app/modules/billing/` | Plan catalog (`GET /api/v1/billing/plans`) and Stripe billing seam (Phase 7). |
| `tests/conftest.py` | Pytest `TestClient` fixture. |
| `tests/test_health.py` | Verifies `/`, `/api/v1/health`, `/api/v1/docs`, and `/api/v1/openapi.json`. |
| `tests/test_modules.py` | Verifies all 12 module status routes and commercial offer definitions. |
| `tests/test_exceptions.py` | Verifies JSON error envelopes and honest failure of unconfigured adapters. |

---

## Frontend (`frontend/`)

| Path | Responsibility |
| --- | --- |
| `.env.example` | Public frontend environment variable template (`NEXT_PUBLIC_*`). |
| `package.json`, `tsconfig.json`, `next.config.ts`, `postcss.config.mjs`, `tailwind.config.ts`, `components.json` | Next.js 15, TypeScript, Tailwind CSS 3.4, and shadcn/ui configuration. |
| `src/app/globals.css` | Design tokens (warm alabaster canvas, carbon ink, signal vermilion), grid background, viewfinder corner utility. |
| `src/app/layout.tsx` | Root layout importing bundled `@fontsource-variable` fonts (`Inter`, `Plus Jakarta Sans`, `JetBrains Mono`) for deterministic offline/CI builds. |
| `src/app/page.tsx` | Public landing page with composition stripboard diagram, authenticity promise, and Starter vs. Agency plan overview. |
| `src/app/(auth)/layout.tsx` | Split-panel studio auth layout. |
| `src/app/(auth)/login/page.tsx` | Login screen (honest Phase 2 notice; disabled submit). |
| `src/app/(auth)/register/page.tsx` | Registration screen (honest Phase 2 notice; disabled submit). |
| `src/app/(workspace)/layout.tsx` | Authenticated workspace shell wrapper. |
| `src/app/(workspace)/dashboard/page.tsx` | Plan allowance cards (`0/12`, `0/3`, `0/1`) and live `/api/v1/health` integration table. |
| `src/app/(workspace)/products/page.tsx` | Products empty state & catalog table schema preview. |
| `src/app/(workspace)/projects/page.tsx` | Creative projects empty state & monthly brief allowance. |
| `src/app/(workspace)/library/page.tsx` | Video library empty state & aspect-ratio format badges. |
| `src/app/(workspace)/approvals/page.tsx` | Approval queues preview (1 Starter / 5 Agency) & empty state. |
| `src/app/(workspace)/analytics/page.tsx` | Analytics empty state with unpopulated metric slots. |
| `src/app/(workspace)/settings/page.tsx` | Read-only workspace profile, secrets policy, and commercial offer summary. |
| `src/components/ui/*` | Reusable shadcn/ui primitives (`button`, `card`, `badge`, `input`, `label`, `separator`, `table`, `progress`). |
| `src/components/brand/LogoMark.tsx` | FrameTest AI geometric viewfinder brand mark. |
| `src/components/layout/AppShell.tsx` | Responsive desktop sidebar, mobile drawer, and sticky top bar. |
| `src/components/layout/ApiStatusBadge.tsx` | Live fetch badge showing `API Connected`, `Checking API`, or `API Offline`. |
| `src/components/layout/EmptyState.tsx` | Consistent honest empty state card with phase badge. |
| `src/components/layout/PageHeader.tsx` | Consistent editorial page header component. |
| `src/lib/api.ts` | Typed API URL helper, health fetch client, and shared commercial offer constants. |
| `src/lib/navigation.ts` | Sidebar navigation items and phase tags. |
| `src/lib/utils.ts` | Tailwind `cn()` class merge utility. |

---

## Video Engine (`video-engine/`)

| Path | Responsibility |
| --- | --- |
| `.env.example` | Worker environment template for S3, FFmpeg, and callback secrets. |
| `package.json`, `tsconfig.json` | Isolated TypeScript workspace for rendering contracts. |
| `remotion.config.ts` | Documented H.264 / `yuv420p` / CRF 20 encoder blueprint. |
| `src/types/manifest.ts` | Zod schemas defining `RenderManifest`, `OpeningHookSpec`, `CaptionCue`, `CtaOverlaySpec`, and `AspectRatio`. |
| `src/utils/aspectRatios.ts` | Resolution and safe-area presets for `9:16`, `4:5`, `1:1`, and `16:9` plus `msToFrames()`. |
| `src/compositions/ProductAdVariation.tsx` | Pure timeline frame calculation blueprint (no fake rendering). |
| `src/components/README.ts` | Documents the 4 planned Remotion layers for Phase 6. |
| `src/index.ts` | Barrel export for shared video-engine contracts. |

---

## Documentation (`docs/`)

- `PROJECT_ARCHITECTURE.md`
- `COMPLETE_FILE_GUIDE.md`
- `DEVELOPMENT_ROADMAP.md`
- `DATABASE_DESIGN.md`
- `VIDEO_ENGINE_ARCHITECTURE.md`
- `API_DESIGN.md`
- `AUTHENTICATION_AND_SECURITY.md` *(added in Phase 2)*
- `BRAND_MANAGEMENT.md` *(added in Phase 3)*
- `PRODUCT_CATALOG.md` *(added in Phase 3)*
- `MEDIA_STORAGE_AND_UPLOADS.md` *(added in Phase 3)*
- `AI_GENERATION_AND_CLAIM_VALIDATION.md` *(added in Phase 4)*
- `APPROVAL_WORKFLOW.md` *(added in Phase 5)*
- `REVIEW_AND_AUTHENTICITY_CHECKLIST.md` *(added in Phase 5)*
- `VIDEO_RENDERING_ARCHITECTURE.md` *(added in Phase 6)*
- `RENDER_WORKER_SETUP.md` *(added in Phase 6)*
- `EXPORT_AND_USAGE_SYSTEM.md` *(added in Phase 6)*
- `STRIPE_BILLING_SETUP.md` *(added in Phase 7)*
- `ANALYTICS_AND_META_CSV_IMPORT.md` *(added in Phase 7)*
- `PRODUCTION_DEPLOYMENT.md` *(added in Phase 7)*
- `PRODUCTION_SECURITY_CHECKLIST.md` *(added in Phase 7)*
- `END_TO_END_TEST_REPORT.md` *(added in Phase 8)*
- `SECURITY_AUDIT_REPORT.md` *(added in Phase 8)*
- `PRODUCTION_READINESS_CHECKLIST.md` *(added in Phase 8)*
- `KNOWN_LIMITATIONS.md` *(added in Phase 8)*
- `PILOT_LAUNCH_CHECKLIST.md` *(added in Phase 9)*
- `CUSTOMER_ONBOARDING.md` *(added in Phase 9)*
- `REAL_WORLD_TESTING_GUIDE.md` *(added in Phase 9)*
- `EXTERNAL_INTEGRATION_VERIFICATION.md` *(added in Phase 9)*

## Phase 9 Additions

- `backend/alembic/versions/20270101_0007_phase9_pilot_feedback.py` — Adds `export_records.first_downloaded_at` and `pilot_feedback` table.
- `backend/app/modules/pilot/{models,schemas,service,router}.py` — Real DB-backed 9-step onboarding checklist, 7 activation/retention metrics, and privacy-conscious workspace feedback API.
- `backend/tests/test_pilot_integration.py` — PostgreSQL tests for onboarding progression, `first_downloaded_at`, pilot metrics, feedback validation, and cross-workspace IDOR protection.
- `frontend/src/lib/pilot.ts`, `frontend/src/components/pilot/{OnboardingChecklist,PilotFeedbackCard}.tsx`, updated `dashboard/page.tsx` and `navigation.ts`.
- `video-engine/src/components/{OpeningHookLayer,CaptionOverlayLayer,CtaOverlayLayer}.tsx` — Responsive font scaling for long copy, safe word wrapping, and vertical Caption/CTA separation.

## Phase 8 Additions

- `backend/tests/test_e2e_customer_journey.py` — Complete 17-step customer journey test + delete-integrity guards + security headers + `/api/v1/health/ready`.
- `backend/app/api/v1/endpoints/health.py` — Added `GET /api/v1/health/ready` distinguishing `reachable`, `configured`, `credentials_missing`, and `unavailable` without exposing secrets.
- Hardening fixes across `backend/app/main.py`, `backend/app/core/exceptions.py`, `backend/app/modules/{assets,brands,products,ai}/service.py`, and `frontend/next.config.ts`.

## Phase 7 Additions

- `backend/alembic/versions/20261231_0006_phase7_billing_analytics.py` — Additive migration for `billing_customers`, `subscriptions`, `stripe_webhook_events`, `analytics_imports`, and `variation_metric_snapshots`.
- `backend/app/modules/billing/{models,schemas,stripe_client,service,router}.py` — Official Stripe SDK adapter, Checkout, Customer Portal, signature-verified idempotent webhooks, out-of-order protection, and entitlement sync.
- `backend/app/modules/analytics/{models,schemas,csv_parser,service,router}.py` — Meta Ads Manager CSV parser/preview, explicit variation mapping, deduplication, exact Decimal aggregation, safe KPIs, and evidence-based insights.
- `backend/Dockerfile`, `backend/Dockerfile.worker`, `frontend/Dockerfile`, updated `docker-compose.yml` — Non-root production container definitions and integrated local stack (Postgres 17, MinIO, API, worker, frontend).
- `backend/tests/{test_billing_integration,test_analytics_integration}.py` — Comprehensive Phase 7 billing, webhook, analytics, CSV, and isolation tests.
- `frontend/src/lib/{billing,analytics}.ts`, updated `settings/page.tsx` and `analytics/page.tsx` — Live Stripe billing panel and Meta CSV analytics dashboard.

## Phase 6 Additions

- `video-engine/src/components/{OpeningHookLayer,AuthenticDemoLayer,CaptionOverlayLayer,CtaOverlayLayer}.tsx` — Four isolated Remotion composition layers preserving original product footage.
- `video-engine/src/compositions/ProductAdVariation.tsx`, `src/Root.tsx`, `src/entry.ts`, `src/render.ts` — Full Remotion + Zod + ephemeral Range server MP4 renderer CLI.
- `backend/alembic/versions/20261230_0005_phase6_render_exports.py` — Additive migration updating `ck_media_assets_media_type` and adding `render_jobs`, `export_records`, and `usage_ledger_entries`.
- `backend/app/modules/video_rendering/{fingerprint,models,schemas,runner,service,worker,router}.py` — Approval/fingerprint gate, row-locked quota reservation, `FOR UPDATE SKIP LOCKED` worker, stale-lock recovery, Remotion runner, and FFprobe inspector.
- `backend/app/modules/exports/{models,schemas,service,router}.py` — Export records, append-only usage ledger, presigned MP4 downloads, and real dashboard stats.
- `backend/tests/test_renders_exports_integration.py` — PostgreSQL tests for approval gate, tampering detection, 4 aspect ratios, Starter 12-export concurrency cap, Agency unlimited, retry/cancel ledger behavior, worker locking/recovery, upload failures, RBAC, and cross-workspace isolation.
- `frontend/src/lib/renders.ts` — Typed render job, quota, export, and dashboard stats API client.
- `frontend/src/app/(workspace)/{dashboard,library,approvals,projects}/page.tsx` — Live export stats, MP4 preview/download library, render queue controls, and approval-gated render triggers.

## Phase 5 Additions

- `backend/alembic/versions/20261230_0004_phase5_approvals.py` — Additive PostgreSQL migration for `approval_queues`, `approval_items`, `review_comments`, and `approval_history_events`.
- `backend/app/modules/approvals/{models,schemas,service,router}.py` — Row-locked queue limits (1 Starter / 5 Agency), strict state machine, 6-point human authenticity checklist, authorized blocked-override auditing, comments, and history.
- `backend/tests/test_approvals_integration.py` — PostgreSQL tests for queue CRUD, concurrency, transitions, checklist, override audit, comments, RBAC, and isolation.
- `frontend/src/lib/approvals.ts` — Typed approval queue, checklist, comment, and history client.
- `frontend/src/app/(workspace)/approvals/page.tsx` — Live Approvals workspace connected to FastAPI & PostgreSQL.

## Phase 4 Additions

- `backend/alembic/versions/20261230_0003_phase4_ai_creative.py` — Additive PostgreSQL migration for `creative_briefs`, `ai_generation_runs`, and `ad_variations`.
- `backend/app/modules/ai/{models,schemas,prompting,claim_validator,provider,service,router}.py` — Gemini REST adapter, prompt-injection scanner, deterministic claim validator, row-locked Starter 3/month quota, brief CRUD, and generation audit trail.
- `backend/tests/test_ai_creative_integration.py` — Full PostgreSQL integration tests covering brief CRUD, concurrency safety (5 threads vs. Starter 3-brief cap), insufficient evidence pre-check, claim blocking, prompt injection, RBAC/IDOR, and `httpx.MockTransport` Gemini adapter retries/errors.
- `frontend/src/lib/ai.ts` — Typed creative brief, quota, run, and variation API client.
- `frontend/src/app/(workspace)/projects/page.tsx` — Connected Creative Projects workspace with brief form, quota bar, 3 variation cards, validation warnings, and generation history audit timeline.

## Phase 3 Additions

- `backend/app/core/validation.py` — URL, hex color, currency, SHA-256, slug, secure object-key, and magic-byte validators.
- `backend/alembic/versions/20261229_0002_phase3_brands_products_media.py` — Additive PostgreSQL migration for `brands`, `products`, and `media_assets`.
- `backend/app/modules/{brands,products,assets}/*` — Live CRUD, plan limits, claim guardrails, and presigned S3 upload verification.
- `backend/tests/test_brands_products_integration.py` — Real PostgreSQL brand/product/isolation tests.
- `backend/tests/test_media_storage_integration.py` — Upload initiation, magic-byte, SHA-256, preview, deletion, and isolation tests with `InMemoryStorageAdapter`.
- `frontend/src/lib/{brands,products,assets}.ts` — Typed API clients, Web Crypto SHA-256 hashing, and direct-to-S3 XHR uploader.
- `frontend/src/components/brands/BrandForm.tsx` — Reusable accessible brand create/edit form.
- `frontend/src/app/(workspace)/brands/{page,new/page,[brand_id]/page}.tsx` — Brand management pages.

## Phase 2 Additions

- `docker-compose.yml` — Local PostgreSQL 17 development container specification.
- `backend/app/core/security.py` — Argon2id hashing, password strength rules, JWT creation/verification, opaque token SHA-256 hashing, and CSRF tokens.
- `backend/app/core/csrf.py` — Double-submit CSRF enforcement for cookie-authenticated mutations.
- `backend/app/core/rate_limit.py` — Sliding-window rate limiter protecting auth endpoints.
- `backend/app/core/dependencies.py` — `get_current_user`, `get_current_workspace`, and `require_workspace_role`.
- `backend/app/db/models.py` — Central SQLAlchemy ORM registry for Alembic autogenerate.
- `backend/alembic/versions/20261229_0001_phase2_auth_workspaces.py` — Initial PostgreSQL migration (`users`, `workspaces`, `workspace_members`, `refresh_tokens`).
- `backend/tests/test_auth_integration.py` — Real PostgreSQL auth, rotation, reuse detection, CSRF, and rate-limit tests.
- `backend/tests/test_workspaces_integration.py` — Real PostgreSQL RBAC and cross-workspace isolation tests.
- `backend/tests/test_migrations.py` — Alembic `downgrade base` → `upgrade head` verification.
- `frontend/src/lib/auth.ts` — Typed cookie-based auth & workspace API client plus client password validation.
- `frontend/src/components/auth/AuthProvider.tsx` — Protected-route guard, active workspace switcher, and logout state.
