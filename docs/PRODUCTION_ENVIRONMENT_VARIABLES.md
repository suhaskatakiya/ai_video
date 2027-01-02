# FrameTest AI — Production Environment Variables Reference (Phase 10)

Never commit actual values. Generate secrets inside your hosting provider's secret manager or untracked `.env` files.

## Core Application & Security
| Variable | Required in Prod | Default / Example | Purpose |
| --- | --- | --- | --- |
| `APP_ENV` | **Yes** | `production` | Enables strict startup validation & forces secure cookies |
| `LOG_FORMAT` | Recommended | `json` | Structured logs for cloud log aggregators |
| `CORS_ORIGINS` | **Yes** | `https://app.example.com` | Exact allowed browser origins (credentials enabled) |
| `JWT_SECRET_KEY` | **Yes** | *(32+ random chars)* | HS256/HS384/HS512 signing key |
| `AUTH_COOKIE_SECURE` | **Yes** | `true` | Mandatory HTTPS-only cookies (enforced in prod) |
| `REDIS_URL` | Optional | `redis://...` | Enables shared multi-replica auth rate limiting (falls back to in-memory if unset) |

## Database
| Variable | Required in Prod | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | **Yes** | `postgresql+psycopg://user:pass@host:5432/db` (rejects SQLite and `changeme` placeholders in prod) |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | Optional | SQLAlchemy pool tuning (defaults `10` / `20`) |

## S3-Compatible Object Storage
| Variable | Required in Prod | Purpose |
| --- | --- | --- |
| `S3_BUCKET_NAME` | **Yes** | Private media bucket (enable versioning + CORS for `PUT`/`GET`) |
| `S3_REGION` | **Yes** | AWS region (e.g. `us-east-1`, `auto` for R2) |
| `S3_ENDPOINT_URL` | Optional | Blank for AWS S3; required for MinIO / R2 / B2 |
| `S3_FORCE_PATH_STYLE` | Optional | `true` for MinIO, `false` for AWS S3 |
| `S3_ACCESS_KEY_ID` | **Yes** | Scoped IAM key with `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject`, `s3:ListBucket` |
| `S3_SECRET_ACCESS_KEY` | **Yes** | Corresponding IAM secret key |

## Google Gemini AI
| Variable | Required for Live AI | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | **Yes** | Server-side key passed exclusively in `x-goog-api-key` header |
| `GEMINI_MODEL` | Optional | Default `gemini-2.5-flash` |
| `GEMINI_TIMEOUT_SECONDS` / `GEMINI_MAX_RETRIES` | Optional | Defaults `30` / `2` |

## Stripe Billing (Test Mode first, Live only when authorized)
| Variable | Required for Live Billing | Purpose |
| --- | --- | --- |
| `STRIPE_SECRET_KEY` | **Yes** | `sk_test_...` for staging, `sk_live_...` for live |
| `STRIPE_WEBHOOK_SECRET` | **Yes** | Signing secret (`whsec_...`) for `/api/v1/billing/webhook` |
| `STRIPE_STARTER_PRICE_ID` | **Yes** | Recurring monthly Price ID for Brand Starter |
| `STRIPE_AGENCY_PRICE_ID` | **Yes** | Recurring monthly Price ID for Agency |
| `STRIPE_CHECKOUT_SUCCESS_URL` | **Yes** | `https://app.example.com/settings?billing=success` |
| `STRIPE_CHECKOUT_CANCEL_URL` | **Yes** | `https://app.example.com/settings?billing=cancel` |
| `STRIPE_PORTAL_RETURN_URL` | **Yes** | `https://app.example.com/settings` |

## Rendering Worker
| Variable | Default | Purpose |
| --- | --- | --- |
| `RENDER_WORKER_CONCURRENCY` | `1` | Parallel render slots per worker container (1 recommended per 4 GB RAM) |
| `RENDER_STALE_LOCK_SECONDS` | `900` | Seconds before an abandoned `processing` job is reclaimed |
| `RENDER_TIMEOUT_SECONDS` | `600` | Max duration per render subprocess |
| `FFMPEG_PATH` / `FFPROBE_PATH` | Auto / `/usr/bin/*` | Executable paths |
| `VIDEO_ENGINE_BROWSER_EXECUTABLE` | Auto / `/usr/bin/chromium` | Headless Chrome/Chromium binary |

## Frontend (Build-Time Public Variables Only)
- `NEXT_PUBLIC_APP_NAME` (`"FrameTest AI"`)
- `NEXT_PUBLIC_API_BASE_URL` (`https://api.example.com`)
- `NEXT_PUBLIC_API_V1_PREFIX` (`/api/v1`)
