# FrameTest AI — Development Roadmap

Each phase produces a verified, testable milestone before advancing to the next.

| Phase | Name | Primary Deliverables | Status |
| --- | --- | --- | --- |
| **Phase 1** | Project Initialization & Architecture | Monorepo structure, Next.js + shadcn/ui shell, 10 initial pages, FastAPI modular backend, Remotion contract architecture, docs, tests. | **Complete** |
| **Phase 2** | Database, Auth & Multi-Tenancy | PostgreSQL connection, Alembic initial migration, `users`, `workspaces`, `workspace_members`, Argon2/bcrypt password hashing, JWT + refresh tokens, RBAC guards, live `/login` & `/register`. | Recommended Next |
| **Phase 3** | Brand Profile, Products & S3 Media Uploads | Brand voice & prohibited claims, Product CRUD with verified facts, S3-compatible presigned uploads, SHA-256 checksum capture, video metadata extraction, live `/products` & `/library`. | Planned |
| **Phase 4** | Gemini AI Creative Brief & Variation Engine | Google Gemini SDK adapter, 3 briefs/month quota guard, grounded opening hook / caption / CTA generation, unsupported-claim validation filter, prompt audit log, live `/projects`. | Planned |
| **Phase 5** | Review & Approval Queue Workflow | 1 approval queue (Starter) & 5-queue schema (Agency), timestamped comments, authenticity checklist, state transitions (`pending_review` → `approved` / `changes_requested` / `rejected`), live `/approvals`. | Planned |
| **Phase 6** | Remotion + FFmpeg Video Rendering & Exports | Install Remotion & FFmpeg, build `OpeningHookLayer`, `AuthenticDemoLayer`, `CaptionOverlayLayer`, `CtaOverlayLayer`, async render queue, S3 MP4 upload, 12 exports/month quota ledger. | Planned |
| **Phase 7** | Billing, Analytics & Production Hardening | Stripe subscriptions & webhooks, Starter/Agency entitlement checks, ad performance CSV import & variation comparison charts, rate limiting, observability, deployment pipelines. | Planned |

---

## Recommended Phase 2 Scope

When Phase 2 is approved, focus strictly on establishing the authenticated multi-tenant foundation:

1. Provision PostgreSQL (local Docker Compose or managed database URL in `backend/.env`).
2. Implement SQLAlchemy models and first Alembic migration for `workspaces`, `users`, `workspace_members`, and `refresh_tokens`.
3. Implement secure password hashing, JWT access tokens, rotating refresh tokens, and FastAPI auth dependencies (`get_current_user`, `get_current_workspace`).
4. Connect `/login`, `/register`, and workspace session state in the Next.js frontend.
5. Add integration tests verifying tenant isolation and auth error paths.
