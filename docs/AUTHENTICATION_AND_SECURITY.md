# FrameTest AI — Authentication and Security

## 1. Overview

Phase 2 implements production-oriented, cookie-first authentication and multi-tenant workspace isolation backed by **PostgreSQL 17** and **SQLAlchemy 2.0**.

- **Zero raw secrets in source control:** Signing keys and database URLs come strictly from environment variables (`backend/.env`).
- **Zero authentication tokens in `localStorage`:** Browsers receive `HttpOnly` cookies (`ft_access_token`, `ft_refresh_token`).
- **Zero account enumeration:** Unknown emails and wrong passwords return the exact same HTTP `401` message with dummy Argon2id timing equalization.

---

## 2. Password Hashing & Validation

- Algorithm: **Argon2id** (`argon2-cffi`) with OWASP-aligned parameters (`time_cost=3`, `memory_cost=65536`, `parallelism=4`, `hash_len=32`, `salt_len=16`).
- Transparent rehashing check via `password_needs_rehash()` on successful login.
- Policy enforced on both client and server:
  - Minimum 10 characters (max 128)
  - Uppercase, lowercase, digit, and special character required
- Validation errors (`422`) are sanitized so raw password inputs are never echoed back in JSON responses.

---

## 3. Token Lifecycle (JWT + Rotating Refresh Tokens)

```mermaid
sequenceDiagram
    participant C as Client (Browser)
    participant A as FastAPI (/api/v1/auth)
    participant DB as PostgreSQL

    C->>A: POST /login (email, password)
    A->>DB: Verify Argon2id hash & insert refresh_token (SHA-256 hash + family_id)
    A-->>C: Set HttpOnly ft_access_token (15m), HttpOnly ft_refresh_token (14d), readable ft_csrf_token

    C->>A: POST /refresh (ft_refresh_token cookie + X-CSRF-Token header)
    A->>DB: SELECT ... FOR UPDATE by token_hash
    alt Token already revoked (REUSE DETECTED)
        A->>DB: Revoke ALL tokens in family_id
        A-->>C: 401 refresh_token_reused + clear cookies
    else Token valid & unrevoked
        A->>DB: Mark old token revoked, insert new token in same family_id
        A-->>C: Rotate cookies + fresh access token
    end

    C->>A: POST /logout (with X-CSRF-Token)
    A->>DB: Revoke entire token family_id
    A-->>C: Clear all auth & CSRF cookies
```

- **Access tokens:** Signed JWT (`HS256` default, configurable `HS384`/`HS512`), 15-minute TTL, verified for signature, `exp`, `iat`, `iss`, `sub`, `jti`, and `type="access"`.
- **Refresh tokens:** 48-byte CSPRNG opaque tokens (`secrets.token_urlsafe(48)`). Only the **SHA-256 hex digest** is persisted in PostgreSQL (`refresh_tokens.token_hash`).
- **Path scoping:** `ft_refresh_token` is scoped strictly to `/api/v1/auth` so it is not transmitted on normal API requests.

---

## 4. CSRF Protection

Cookie-authenticated state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) use a **double-submit CSRF token** pattern:

1. Server sets a readable cookie `ft_csrf_token` alongside the `HttpOnly` auth cookies.
2. Frontend `apiFetch()` automatically reads `ft_csrf_token` and attaches `X-CSRF-Token`.
3. Server performs constant-time comparison (`secrets.compare_digest`) via `enforce_csrf_for_cookies()`.
4. API clients authenticating purely with `Authorization: Bearer <token>` bypass CSRF checks cleanly because ambient cookies are not used.

---

## 5. Multi-Tenant Isolation & RBAC

Roles defined in `workspace_members.role` (enforced via PostgreSQL `CHECK` constraint):

| Role | Read Workspace & Members | Update Workspace (`PATCH`) |
| --- | --- | --- |
| `OWNER` | Allowed | Allowed |
| `ADMIN` | Allowed | Allowed |
| `EDITOR` | Allowed | Denied (`403 insufficient_role`) |
| `VIEWER` | Allowed | Denied (`403 insufficient_role`) |

Cross-workspace isolation:

- `get_current_workspace` joins `workspaces` with `workspace_members` scoped to `current_user.id`.
- Attempting to access or mutate another tenant's workspace returns `404 Workspace not found.` so resource existence is never leaked (prevents IDOR enumeration).

---

## 6. Rate Limiting

- Sliding-window limiter (`app/core/rate_limit.py`) protects `/auth/register`, `/auth/login`, and `/auth/refresh` per client IP.
- Exceeding limits returns `429 Too Many Requests` with `Retry-After`.
- *Deployment note:* In multi-replica production deployments, replace the in-process store with Redis.

---

## 7. Cookie & Production Checklist

- `AUTH_COOKIE_SECURE` is automatically forced `True` when `APP_ENV` is `staging` or `production`.
- Set a cryptographically random `JWT_SECRET_KEY` (≥32 characters):
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```
- Serve frontend and backend over HTTPS with explicit `CORS_ORIGINS` allowlist.
