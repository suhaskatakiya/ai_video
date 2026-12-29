# FrameTest AI

**FrameTest AI** is a multi-tenant SaaS platform that helps e-commerce and homeware brands generate, review, approve, and test multiple video advertisement variations from their existing product demonstration footage — while keeping the original product demo completely authentic.

Instead of synthesizing fake product capabilities or unsupported claims, FrameTest AI preserves your real demonstration clip and systematically varies the **opening hook**, **captions**, and **call-to-action (CTA)** across ad-ready aspect ratios.

---

## Commercial Offer & Product Principles

| Capability | Initial Offer (Starter) | Future Offer (Agency) |
| --- | --- | --- |
| Brands per subscription | 1 brand | Multi-brand (planned) |
| Captioned video exports / month | 12 exports | Higher tier (planned) |
| Product creative briefs / month | 3 briefs | Higher tier (planned) |
| Variations per product demo | Multiple opening hooks, captions & CTAs | Same authentic pipeline |
| Approval queues | 1 workspace queue | 5 separate approval queues |

**Authenticity Guarantee:** The original product demonstration footage is never altered to invent features, visual effects, or unsupported product claims.

---

## Phase Status

> **Current Stage: Phase 1 — Project Initialization and Architecture**
>
> This repository currently establishes the monorepo layout, FastAPI modular architecture, Next.js + TypeScript + Tailwind CSS + shadcn/ui application shell, Remotion video engine architecture, configuration templates, and engineering documentation.
>
> Database persistence, authentication, S3 media uploads, Gemini AI generation, and Remotion/FFmpeg video rendering are intentionally **not yet active**. All unimplemented UI views display honest empty states.

---

## Monorepo Structure

```text
frametest-ai/
├── frontend/        # Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui
├── backend/         # Python, FastAPI, SQLAlchemy, Pydantic, Alembic
├── video-engine/    # Remotion + FFmpeg rendering architecture & specs
├── docs/            # Architecture, database, API, roadmap & file guides
├── scripts/         # Local development & verification helper scripts
├── .env.example     # Root environment variable template (no real secrets)
├── .gitignore       # Monorepo ignore rules
└── README.md
```

---

## Technology Stack

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS 3.4, shadcn/ui (Radix UI + CVA), Lucide Icons
- **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Uvicorn, Pytest
- **Database:** PostgreSQL (wiring scheduled for Phase 2)
- **AI Architecture:** Google Gemini API adapter interface (scheduled for Phase 4)
- **Video Engine:** Remotion + FFmpeg architecture (rendering scheduled for Phase 6)
- **Object Storage:** S3-compatible storage abstraction (scheduled for Phase 3)

---

## Quick Start (Local Development)

### Prerequisites

- Node.js 20+ (verified with `v24.16.0`) and `pnpm` or `npm`
- Python 3.11+ (verified with `3.13.5`)
- PostgreSQL 15+ *(not required to boot Phase 1 health/docs endpoints; required in Phase 2)*
- FFmpeg *(not required in Phase 1; required in Phase 6 video rendering)*

### 1. Configure Environment Variables

Copy the example templates (do not commit `.env` files):

```powershell
Copy-Item .env.example .env
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local
Copy-Item video-engine\.env.example video-engine\.env
```

### 2. Backend Setup (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- Swagger UI: `http://127.0.0.1:8000/api/v1/docs`
- ReDoc: `http://127.0.0.1:8000/api/v1/redoc`

Run backend tests:

```powershell
pytest
```

### 3. Frontend Setup (Next.js)

```powershell
cd frontend
pnpm install
pnpm dev
```

Open `http://localhost:3000`.

Build for production:

```powershell
pnpm typecheck
pnpm build
```

### 4. Verification Script

From the repository root:

```powershell
.\scripts\verify.ps1
```

---

## Documentation Index

- [Project Architecture](docs/PROJECT_ARCHITECTURE.md)
- [Complete File Guide](docs/COMPLETE_FILE_GUIDE.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [Video Engine Architecture](docs/VIDEO_ENGINE_ARCHITECTURE.md)
- [API Design](docs/API_DESIGN.md)

---

## Security & Operational Notes

- Never place API keys, database credentials, or signing secrets in source code or documentation.
- Push to GitHub manually — automated pushes are intentionally excluded from project scripts.
- External services (PostgreSQL, S3, Gemini API, Stripe) are abstracted behind clean interfaces and clearly report `not_configured` status until credentials are supplied.
