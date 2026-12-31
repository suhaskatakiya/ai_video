# FrameTest AI — API Design

## 1. Conventions

- **Base Path:** `/api/v1`
- **Documentation:** `/api/v1/docs` (Swagger UI), `/api/v1/redoc` (ReDoc), `/api/v1/openapi.json`
- **Tracing Headers:** `X-Request-ID`, `X-Process-Time-Ms`
- **Authentication:** `HttpOnly` cookie (`ft_access_token`) + CSRF header (`X-CSRF-Token` matching `ft_csrf_token`), or `Authorization: Bearer <token>` for non-browser API clients.
- **Error Envelope:** Consistent JSON envelope with sanitized validation errors (raw sensitive fields are never echoed back).

---

## 2. Active Phase 1 & Phase 2 Endpoints

### System & Health
| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/` | Public | Root API summary |
| `GET` | `/api/v1/health` | Public | Live PostgreSQL `SELECT 1` probe + external integration readiness |
| `GET` | `/api/v1/billing/plans` | Public | Starter & future Agency plan definitions |
| `GET` | `/api/v1/{module}/status` | Public | Status for all 12 domain modules (`auth`, `users`, `workspaces` now `active`) |

### Authentication (`/api/v1/auth`)
| Method | Path | Auth / Protection | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Public + Rate Limited | Creates user (Argon2id), default workspace (`OWNER`), and sets auth/CSRF cookies |
| `POST` | `/api/v1/auth/login` | Public + Rate Limited | Authenticates user with generic error message and sets auth/CSRF cookies |
| `POST` | `/api/v1/auth/refresh` | Refresh Cookie/Body + CSRF + Rate Limited | Rotates refresh token; detects reuse and revokes token family |
| `POST` | `/api/v1/auth/logout` | Cookie + CSRF | Revokes active token family and clears cookies |
| `GET` | `/api/v1/auth/me` | Required | Returns authenticated user profile and workspace memberships |

### Workspaces (`/api/v1/workspaces`)
| Method | Path | Auth / RBAC | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/workspaces` | Authenticated | Lists only workspaces where user is a member |
| `POST` | `/api/v1/workspaces` | Authenticated + CSRF | Creates a new isolated workspace and assigns caller as `OWNER` |
| `GET` | `/api/v1/workspaces/{workspace_id}` | Member (`OWNER`/`ADMIN`/`EDITOR`/`VIEWER`) | Returns workspace details (`404` for non-members) |
| `PATCH` | `/api/v1/workspaces/{workspace_id}` | `OWNER` or `ADMIN` + CSRF | Updates workspace name/status (`403` for `EDITOR`/`VIEWER`, `404` for non-members) |
| `GET` | `/api/v1/workspaces/{workspace_id}/members` | Member | Lists members and safe user summaries (no password hashes) |

### Brands, Products & Media Assets (Phase 3 Active)
| Method | Path | Auth / RBAC | Purpose |
| --- | --- | --- | --- |
| `POST` / `GET` | `/api/v1/brands` | `OWNER`/`ADMIN` write · Member read | Create brand (Starter limit 1) / list brands + allowance |
| `GET` / `PATCH` / `DELETE` | `/api/v1/brands/{brand_id}` | Member read · `OWNER`/`ADMIN` write/delete | Brand profile, logo link, safe delete (`409` if deps exist) |
| `POST` / `GET` | `/api/v1/products` | `OWNER`/`ADMIN`/`EDITOR` write · Member read | Create product / filter by `brand_id`, `status`, `search` |
| `GET` / `PATCH` / `DELETE` | `/api/v1/products/{product_id}` | Member read · `EDITOR+` write · `ADMIN+` delete | Product details, claim conflict validation, safe delete |
| `POST` | `/api/v1/assets/upload-init` | `OWNER`/`ADMIN`/`EDITOR` | Validate rights/MIME/size, issue presigned PUT URL |
| `POST` | `/api/v1/assets/{asset_id}/complete` | `OWNER`/`ADMIN`/`EDITOR` | Verify existence, size, magic bytes, streaming SHA-256 |
| `GET` | `/api/v1/assets` | Member | List/filter media library with presigned preview URLs |
| `GET` | `/api/v1/assets/{asset_id}/download-url` | Member | Fresh short-lived presigned GET URL |
| `DELETE` | `/api/v1/assets/{asset_id}` | `OWNER`/`ADMIN` | Safe delete (unlinks logo ref + removes S3 object) |

### AI Creative Generation (Phase 4 Active)
| Method | Path | Auth / RBAC | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/ai/status` | Public | Reports active status & whether `GEMINI_API_KEY` is configured |
| `GET` | `/api/v1/ai/quota` | Member | Current calendar-month brief usage vs. plan limit |
| `POST` / `GET` | `/api/v1/ai/briefs` | `EDITOR+` write · Member read | Create brief (row-locked 3/mo Starter limit) / list & filter |
| `GET` / `PATCH` / `DELETE` | `/api/v1/ai/briefs/{brief_id}` | Member read · `EDITOR+` write · `ADMIN+` delete | Brief details, updates, cascade delete |
| `POST` | `/api/v1/ai/briefs/{brief_id}/generate` | `OWNER`/`ADMIN`/`EDITOR` | Generate or regenerate 3 grounded, claim-validated variations |
| `GET` | `/api/v1/ai/briefs/{brief_id}/runs` | Member | Full generation audit trail & injection flags |
| `GET` | `/api/v1/ai/briefs/{brief_id}/variations` | Member | Active variations (`?include_history=true` for prior runs) |

### Review & Approval Queues (Phase 5 Active)
| Method | Path | Auth / RBAC | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/approvals/quota` | Member | Queue usage vs. limit (`1` Starter / `5` Agency) |
| `POST` / `GET` | `/api/v1/approvals/queues` | `OWNER`/`ADMIN` write · Member read | Create queue (row-locked limit) / list with counts |
| `GET` / `PATCH` / `DELETE` | `/api/v1/approvals/queues/{queue_id}` | Member read · `ADMIN+` write/delete | Queue details, updates, safe delete (`409` if items exist) |
| `POST` | `/api/v1/approvals/items` | `OWNER`/`ADMIN`/`EDITOR` | Submit variation to review queue (prevents duplicates) |
| `GET` | `/api/v1/approvals/queues/{queue_id}/items` | Member | List queue items (`?state=`) with variation preview |
| `GET` | `/api/v1/approvals/items/{item_id}` | Member | Full item details, comments, and history |
| `POST` | `/api/v1/approvals/items/{item_id}/approve` | `OWNER`/`ADMIN` | Approve (requires 6-point checklist + override for blocked) |
| `POST` | `/api/v1/approvals/items/{item_id}/request-changes` | `OWNER`/`ADMIN` | Request changes with mandatory feedback |
| `POST` | `/api/v1/approvals/items/{item_id}/reject` | `OWNER`/`ADMIN` | Reject with mandatory reason |
| `POST` | `/api/v1/approvals/items/{item_id}/resubmit` | `OWNER`/`ADMIN`/`EDITOR` | Resubmit from `changes_requested` preserving history |
| `POST` | `/api/v1/approvals/items/{item_id}/comments` | `OWNER`/`ADMIN`/`EDITOR` | Add immutable timestamped review comment |
| `GET` | `/api/v1/approvals/items/{item_id}/history` | Member | Chronological audit events and comments |

### Video Rendering & MP4 Exports (Phase 6 Active)
| Method | Path | Auth / RBAC | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/renders/quota` | Member | Current monthly export usage, limit (`12` Starter / `null` Agency), and remaining |
| `POST` | `/api/v1/renders` | `OWNER`/`ADMIN`/`EDITOR` | Approval-gated render creation with row-locked quota reservation & immutable manifest |
| `GET` | `/api/v1/renders` | Member | List workspace render jobs (`?status=`) |
| `GET` | `/api/v1/renders/{job_id}` | Member | Retrieve job status, progress, checksums, and manifest snapshot |
| `POST` | `/api/v1/renders/{job_id}/retry` | `OWNER`/`ADMIN`/`EDITOR` | Retry a `failed` job without double-charging active reservations |
| `POST` | `/api/v1/renders/{job_id}/cancel` | `OWNER`/`ADMIN`/`EDITOR` | Cancel `queued`/`processing` job and release reserved ledger unit |
| `GET` | `/api/v1/exports` | Member | List completed MP4 exports (`?brand_id=&product_id=&aspect_ratio=`) |
| `GET` | `/api/v1/exports/stats` | Member | Live dashboard statistics (total, monthly, remaining quota, active jobs) |
| `GET` | `/api/v1/exports/{export_id}` | Member | Retrieve export details & preview URL |
| `GET` | `/api/v1/exports/{export_id}/download` | Member | Generate short-lived presigned MP4 download URL |

### Billing & Stripe Subscriptions (Phase 7 Active)
| Method | Path | Auth / RBAC | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/billing/plans` | Public | Starter & Agency commercial offer definitions |
| `GET` | `/api/v1/billing/summary` | Member | Current plan, Stripe subscription status, entitlement state, and live usage |
| `POST` | `/api/v1/billing/checkout` | `OWNER`/`ADMIN` | Create Stripe Checkout session from server-side Price ID |
| `POST` | `/api/v1/billing/portal` | `OWNER`/`ADMIN` | Create Stripe Customer Portal session |
| `POST` | `/api/v1/billing/webhook` | Stripe Signature | Idempotent, out-of-order-safe webhook processor |

### Creative Performance Analytics (Phase 7 Active)
| Method | Path | Auth / RBAC | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/analytics/overview` | Member | Workspace totals and zero-denominator-safe KPIs (`?start_date=&end_date=`) |
| `GET` | `/api/v1/analytics/variations` | Member | Paginated variation performance metrics |
| `GET` | `/api/v1/analytics/variations/{variation_id}` | Member | Raw snapshots + derived KPIs for one variation |
| `GET` | `/api/v1/analytics/products/{product_id}` | Member | Product-level aggregate performance |
| `GET` | `/api/v1/analytics/creative-comparison` | Member | Opening comparison + deterministic evidence insights |
| `GET` | `/api/v1/analytics/mappable-variations` | Member | Variations & exports available for explicit CSV row mapping |
| `POST` | `/api/v1/analytics/imports/preview` | `OWNER`/`ADMIN`/`EDITOR` | Parse CSV headers, suggest Meta column mappings, sample rows |
| `POST` | `/api/v1/analytics/imports` | `OWNER`/`ADMIN`/`EDITOR` | Validate and import Meta Ads Manager CSV with deduplication |
| `GET` | `/api/v1/analytics/imports` | Member | List import batches and row error counts |
| `GET` | `/api/v1/analytics/imports/{import_id}` | Member | Inspect import batch details and row-level errors |
