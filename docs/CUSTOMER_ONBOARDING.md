# FrameTest AI — Customer Onboarding Guide (Phase 9)

FrameTest AI guides first-time homeware founders through a real, database-backed **9-step Launch Checklist** on `/dashboard`. Progress is computed live from PostgreSQL (`GET /api/v1/pilot/onboarding`) — users can leave and resume at any time without losing state or seeing fake completed steps.

## The 9 Onboarding Steps

| Step | Action | Why It Matters | Route |
| --- | --- | --- | --- |
| 1 | Create workspace | Isolates brand assets, roles, and quotas | `/settings` |
| 2 | Create brand profile | Configures colors, tone, and prohibited claims | `/brands/new` |
| 3 | Add product & verified facts | Grounds AI hooks and captions in real approved claims | `/products` |
| 4 | Upload original product demo | Preserved verbatim inside every exported MP4 | `/library` |
| 5 | Create first creative brief | Defines audience, objective, and opening test angle | `/projects` |
| 6 | Generate three variations | Produces 3 distinct hooks/captions/CTAs with claim validation | `/projects` |
| 7 | Review & approve a variation | Completes the mandatory 6-point human authenticity checklist | `/approvals` |
| 8 | Render your first MP4 | Layers approved copy over checksum-verified footage | `/approvals` |
| 9 | Download finished video | Stamped when `GET /api/v1/exports/{id}/download` executes | `/library` |

## Recovery When Things Fail

- **Upload interrupted:** Retry from `/library`; failed pending assets never overwrite existing demos.
- **Gemini generation error:** Briefs remain saved; regenerate cleanly without losing prior history.
- **Render failure:** Reserved export quota is released automatically (`-1` ledger entry); retrying re-reserves once with zero double-charge.
- **CSV import row errors:** Valid rows commit or corrected files re-import cleanly via `dedupe_key`.
