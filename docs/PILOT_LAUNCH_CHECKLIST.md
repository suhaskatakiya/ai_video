# FrameTest AI — Pilot Launch Checklist (Phase 9)

## Product & UX Readiness (Verified Locally)
- [x] Real 9-step Launch Checklist on `/dashboard` backed by `GET /api/v1/pilot/onboarding`.
- [x] Lightweight privacy-conscious feedback form (`POST /api/v1/pilot/feedback`).
- [x] Real database-backed activation milestones (`GET /api/v1/pilot/metrics`).
- [x] Stale `Phase 7` navigation badge removed from sidebar (`Analytics`).
- [x] Remotion responsive font scaling, word wrapping, and Caption/CTA vertical separation verified.
- [x] Delete-integrity guards (`409 Conflict`) protect original merchant demos, briefs, products, and brands.

## Manual Steps Before Onboarding First External Homeware Founder
- [ ] Configure real S3 / Cloudflare R2 bucket (private, versioned, CORS for `PUT`/`GET` + `Content-Type`).
- [ ] Configure `GEMINI_API_KEY` and run 1 live creative brief generation to verify claim validation against real Gemini responses.
- [ ] Configure Stripe Test Mode (`STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_STARTER_PRICE_ID`, `STRIPE_AGENCY_PRICE_ID`) and verify live webhook sync.
- [ ] Deploy API + independent render worker + Next.js frontend via Docker on staging with HTTPS/TLS and `APP_ENV=production`.
- [ ] Run Playwright browser E2E checks across desktop and mobile viewports against staging.
