# FrameTest AI — Stripe Billing Setup Guide (Phase 7)

## 1. Architecture Overview

FrameTest AI uses the **official `stripe` Python SDK** (`stripe>=11.0.0,<13.0.0`) behind an injectable `StripeProvider` interface (`backend/app/modules/billing/stripe_client.py`).

- **No invented prices:** The backend never accepts client-supplied Stripe Price IDs or amounts. It maps `plan_code` (`starter` | `agency`) strictly to server-side environment variables (`STRIPE_STARTER_PRICE_ID`, `STRIPE_AGENCY_PRICE_ID`).
- **Authoritative sync via webhooks:** Paid entitlements are **never** granted from frontend redirect URLs (`/settings?billing=success`). Only signature-verified Stripe webhook events update `subscriptions` and `workspaces.plan`.
- **Zero card storage:** No card numbers, CVCs, or payment instruments touch FrameTest AI databases.

## 2. Database Tables (`20261231_0006`)

- `billing_customers` — 1:1 mapping of `workspace_id` → `stripe_customer_id`.
- `subscriptions` — Active/tracked Stripe subscription per workspace with `last_event_created_at` to reject out-of-order deliveries.
- `stripe_webhook_events` — Idempotency ledger storing processed `stripe_event_id` values so retried deliveries never duplicate state updates.

## 3. Entitlement & Grace-Period Policy

| Subscription Status | Effective `workspace.plan` | Customer Data |
| --- | --- | --- |
| No Stripe row (existing/local workspaces) | Preserves current `workspace.plan` (`starter` default) | Preserved |
| `active` / `trialing` | Synced to `subscription.plan_code` | Preserved |
| `past_due` (`invoice.payment_failed`) | Retains current plan during Stripe retry window (`grace_period` banner shown) | Preserved |
| `unpaid` / `canceled` / `incomplete_expired` / `paused` | Reverts effective entitlements to `starter` limits | **Never deleted** |

Historical brands, briefs, approvals, media, exports, and analytics remain intact during downgrades or payment failures.

## 4. Stripe Dashboard Configuration

1. Create two Products & recurring Monthly Prices in Stripe (in Test Mode first):
   - **FrameTest AI — Brand Starter** → copy Price ID into `STRIPE_STARTER_PRICE_ID`.
   - **FrameTest AI — Agency** → copy Price ID into `STRIPE_AGENCY_PRICE_ID`.
2. Enable the **Stripe Customer Portal** under *Settings → Billing → Customer portal* (allow plan switching, payment method updates, and cancellation).
3. Configure a **Webhook Endpoint** pointing to `https://<api-domain>/api/v1/billing/webhook` subscribed to:
   - `checkout.session.completed`
   - `customer.subscription.created`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
   - `invoice.paid`
   - `invoice.payment_failed`
4. Copy the signing secret (`whsec_...`) into `STRIPE_WEBHOOK_SECRET`.
5. Set `STRIPE_SECRET_KEY` (`sk_test_...` / `sk_live_...`), `STRIPE_CHECKOUT_SUCCESS_URL`, `STRIPE_CHECKOUT_CANCEL_URL`, and `STRIPE_PORTAL_RETURN_URL`.

## 5. Local Webhook Testing (Stripe CLI)

```powershell
stripe listen --forward-to http://127.0.0.1:8000/api/v1/billing/webhook
```

Use the CLI-printed `whsec_...` as `STRIPE_WEBHOOK_SECRET` in your untracked `backend/.env`.
