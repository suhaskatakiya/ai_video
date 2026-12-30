# FrameTest AI — AI Generation and Claim Validation

## 1. Architecture Overview

Phase 4 implements the server-side **Gemini AI Creative Generation Pipeline** behind the `CreativeAIProvider` abstraction (`backend/app/modules/ai/provider.py`).

- **All AI calls execute strictly on the backend** — `GEMINI_API_KEY` is never exposed to the browser or placed in URL query strings (sent via `x-goog-api-key` HTTP header).
- **Structured JSON output:** Uses Gemini's `responseMimeType: "application/json"` and `responseSchema` paired with strict Pydantic validation (`GeneratedCreativePayload`).
- **Resilience:** Configurable timeouts (`GEMINI_TIMEOUT_SECONDS`), exponential backoff retries on `429`/`5xx`/transport failures (`GEMINI_MAX_RETRIES`, `GEMINI_RETRY_BACKOFF_SECONDS`), and honest `503 external_service_unavailable` when `GEMINI_API_KEY` is unset.
- **Deterministic test mock:** `DeterministicMockCreativeProvider` is used exclusively in automated tests via FastAPI dependency overrides.

---

## 2. Grounded Data & Prompt-Injection Defense (`prompting.py`)

- Immutable `SYSTEM_INSTRUCTION` is separated from user/merchant input.
- All merchant-provided fields (descriptions, brief instructions, brand notes) are JSON-serialized inside `<untrusted_merchant_data>...</untrusted_merchant_data>` delimiters.
- Any accidental closing tags (`</untrusted_merchant_data>`) are neutralized before prompt assembly.
- `detect_prompt_injection_signals()` scans merchant text for known injection patterns (instruction overrides, role swaps, policy bypasses, delimiter escapes, requests to invent claims). Flagged patterns are stored in `ai_generation_runs.prompt_injection_flags` and surfaced transparently as warnings on generated variations.

---

## 3. Deterministic Claim Validation Layer (`claim_validator.py`)

FrameTest AI **never trusts an LLM to self-police compliance**. Every generated variation passes through an independent deterministic validator:

1. **Insufficient evidence pre-check:** If a product has **0 `verified_facts` AND 0 `approved_claims`**, the backend short-circuits *before calling Gemini*, records an `insufficient_evidence` audit run, and instructs the user to add verified evidence on `/products`.
2. **Prohibited claims check (`error` / `blocked`):** Normalized match against combined `brand.prohibited_claims` + `product.prohibited_claims` across opening hook, caption segments, CTA, and creative angle.
3. **Unverified `claims_used` check (`error` / `blocked`):** Every claim listed in `claims_used` must trace back to an entry in `verified_facts` or `approved_claims`.
4. **Unsupported risk-pattern scan (`error` / `blocked`):** Detects potential invented:
   - Certifications/awards (`FDA approved`, `USDA organic`, `CE/ISO certified`, `doctor recommended`, `clinically proven`, `award-winning`, `#1 rated`, `patented`)
   - Guarantees/absolutes (`100% ...`, `guaranteed`, `risk-free`, `lifetime warranty`, `unbreakable`, `miracle`)
   - Statistics/performance numbers (`\d+%`, `\d+x`, `#\d+`, `in \d+ seconds`, `saves/lasts/reduces \d+ ...`) not supported by verified facts or approved claims.
5. **Warnings (`warnings`):** Flags missing `claims_used` citations, duplicate opening hooks within the same run, or detected prompt-injection signals.

Resulting statuses: `passed`, `warnings`, `blocked`, or `insufficient_evidence`.

---

## 4. Concurrency-Safe Starter Quota

- **Starter plan:** 3 creative briefs per workspace per calendar month (UTC `YYYY-MM`).
- **Source of truth:** Read from `BillingService.get_plan_catalog()`.
- **Concurrency lock:** `create_brief()` runs `SELECT ... FROM workspaces WHERE id = :id FOR UPDATE` inside the PostgreSQL transaction before counting `creative_briefs` for the current month. Concurrent requests serialize cleanly and excess calls deterministically receive `402 quota_exceeded`.
- **Agency plan:** `monthly_creative_briefs: null` (unlimited in current billing config).

---

## 5. Audit History & Regeneration

- Every generation or regeneration creates an immutable `ai_generation_runs` record (`run_number`, `provider`, `model`, `prompt_version`, `grounding_snapshot`, `prompt_injection_flags`, `raw_output`, `validation_summary`, `token_usage`, `latency_ms`).
- Previous active variations are flipped to `is_active = false` rather than deleted, preserving full history at `GET /api/v1/ai/briefs/{brief_id}/runs` and `GET /api/v1/ai/briefs/{brief_id}/variations?include_history=true`.
