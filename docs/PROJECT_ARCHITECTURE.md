# FrameTest AI — Project Architecture

## 1. Purpose & Product Vision

**FrameTest AI** is a multi-tenant SaaS platform designed for e-commerce and homeware brands to generate, review, approve, and test multiple video advertisement variations using their **existing product demonstration footage**.

### Commercial Model

| Plan | Status | Brands | Captioned Exports / Mo | Creative Briefs / Mo | Approval Queues |
| --- | --- | --- | --- | --- | --- |
| **Brand Starter** | Initial offer | 1 | 12 | 3 | 1 |
| **Agency** | Future release | TBD (multi-brand) | TBD | TBD | 5 separate queues |

### Authenticity Principle

Original product demonstration footage is treated as an **immutable source of truth**. FrameTest AI systematically swaps:

1. **Opening hooks** (first 1–5 seconds / attention angle)
2. **Synchronized captions** (safe-area-aware, grounded in verified facts)
3. **Call-to-action (CTA) overlays**

The platform **must never** invent product capabilities, alter physical product demonstrations to fabricate effects, or make unsupported claims.

---

## 2. High-Level System Architecture

```mermaid
flowchart LR
    User["Brand Team / Reviewer"] --> FE["Frontend (Next.js + TS + shadcn/ui)"]
    FE -->|"REST JSON /api/v1"| API["Backend API (FastAPI + Pydantic)"]
    API --> DB[("PostgreSQL + Alembic")]
    API --> S3[("S3-Compatible Object Storage")]
    API --> AI["Gemini API Adapter"]
    API -->|"RenderManifest JSON"| VE["Video Engine (Remotion + FFmpeg)"]
    VE -->|"Read immutable demo"| S3
    VE -->|"Upload rendered MP4"| S3
```

---

## 3. Monorepo Layout & Separation of Concerns

```text
frametest-ai/
├── frontend/        # Next.js 15 App Router UI shell & design system
├── backend/         # FastAPI modular monolith API, config, DB & Alembic scaffolding
├── video-engine/    # Remotion + FFmpeg manifest contracts & rendering architecture
├── docs/            # Engineering, database, API, video engine & roadmap docs
├── scripts/         # Local dev & verification PowerShell helpers
├── .env.example     # Root environment template (no secrets)
├── .gitignore       # Monorepo ignore rules
└── README.md
```

Each subsystem (`frontend`, `backend`, `video-engine`) maintains its own dependency manifest, `.env.example`, and TypeScript/Python tooling so services can later be deployed independently (e.g., Vercel for frontend, container service for FastAPI, dedicated worker queue for Remotion/FFmpeg).

---

## 4. Architectural Style

- **Backend:** Modular monolith organized under `backend/app/modules/<domain>/` with explicit boundaries (`router.py`, `schemas.py`, `models.py`, `service.py`). All 12 domain modules (`auth`, `users`, `workspaces`, `brands`, `products`, `assets`, `ai`, `approvals`, `video_rendering`, `exports`, `analytics`, and `billing`) are active on **PostgreSQL 17** with Argon2id auth, S3 presigned uploads, grounded Gemini creative generation, deterministic claim validation, human authenticity approval queues (1 Starter / 5 Agency), approval-gated Remotion + FFmpeg MP4 rendering (12 exports/month Starter), Stripe subscription billing/webhooks, and Meta Ads Manager CSV analytics.
- **Multi-Tenancy:** Every tenant-owned entity enforces `workspace_id` ownership and membership checks via `get_current_workspace` and `require_workspace_role` (`OWNER`, `ADMIN`, `EDITOR`, `VIEWER`). Non-members receive `404` to prevent cross-tenant IDOR enumeration.
- **External Service Abstractions:**
  - `ObjectStorageProvider` (`app/core/storage.py`) abstracts S3-compatible providers (AWS S3, Cloudflare R2, MinIO).
  - `CreativeAIProvider` (`app/modules/ai/service.py`) isolates Gemini API prompts and claim guardrails.
  - `RenderManifest` (`backend/app/modules/video_rendering/schemas.py` & `video-engine/src/types/manifest.ts`) decouples the API from the Remotion worker.
- **Honest Failure Modes:** Unconfigured integrations return `not_configured` in `/api/v1/health` and raise `ExternalServiceUnavailableError` (`503`) rather than returning fabricated output.

---

## 5. Security & Secrets Hygiene

1. **Zero secrets in source control:** All credentials are read from environment variables or untracked `.env` files. `.gitignore` blocks `.env*` except `!.env.example`.
2. **Public vs. private env vars:** Only `NEXT_PUBLIC_*` non-secret configuration values exist in `frontend/`.
3. **Centralized error handling:** Unexpected server exceptions log full stack traces internally but return sanitized JSON envelopes with `request_id` to clients.
4. **CORS & Request Tracing:** Explicit origin allowlist via `CORS_ORIGINS`; every response carries `X-Request-ID` and `X-Process-Time-Ms`.
5. **Authenticity guardrails:** AI requests accept `verified_facts` and `prohibited_claims` explicitly so unsupported copy can be blocked and audited.
