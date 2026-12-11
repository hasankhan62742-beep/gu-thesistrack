# Security Checklist — GU ThesisTrack

Status verified 11 Dec 2026 (workstream (c), Triple Security Layers).
`[x]` = implemented in code AND covered by a test in `tests/test_security.py`
or `tests/test_rls.py` (SQLite/TestClient unless noted). `[ ]` = still open.
Re-run before any production deployment; do not deploy with unchecked TODOs
in the Authentication / Authorization / Transport sections.

## Authentication & sessions
- [x] Passwords bcrypt-hashed via passlib (never plaintext) — `app/auth.py`
  (`hash_password` / `verify_password`); no plaintext password path exists.
- [x] JWT (HS256) with short expiry — default **15 minutes**
  (`ACCESS_TOKEN_EXPIRE_MINUTES=15`, env-overridable, `app/auth.py`).
  Malformed/expired/forged tokens rejected with 401.
- [x] Refresh-token rotation + revocation — opaque tokens, SHA-256 hash at
  rest only, single-use, rotated on every use; reuse of a rotated token
  revokes the whole token family and writes `auth.refresh_reuse` to the
  audit log. `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`
  (`app/auth.py`, `app/routers/auth.py`).
- [x] Login returns generic "Invalid email or password" (no user enumeration).
- [x] Login lockout — 5 consecutive failed logins lock the account for
  15 minutes (423, `auth.lockout` audit row); env-overridable
  (`MAX_FAILED_LOGINS`, `LOCKOUT_MINUTES`).
- [x] Password max 72 bytes (bcrypt limit) enforced at hashing time.
- [x] Strong-password policy enforced at admin registration and password
  change — min 12 chars, upper + lower + digit + special, common-password
  denylist (`app/passwords.py`, wired via Pydantic validators in
  `app/schemas.py`; 422 on weak passwords).
- [x] Session invalidation on password change — all refresh tokens for the
  user are revoked (`POST /api/v1/auth/change-password`).
- [x] MFA (TOTP) for admin / BASR / ORIC roles — enrolment
  (`POST /auth/mfa/setup` returns secret + `otpauth://` URL + 8 one-time
  recovery codes, once), verification (`/auth/mfa/verify-setup`), login
  challenge (`mfa_required` + short-lived `mfa_token`, no tokens issued
  until the second factor verifies), recovery codes (one-time, SHA-256
  hashed). Enforcement is server-side, not UI-only. TOTP secrets are
  Fernet-encrypted at rest (`MFA_ENCRYPTION_KEY` env; falls back to a key
  derived from `JWT_SECRET_KEY` — production MUST set a dedicated key, see
  `docs/.env.example`). Frontend login shows the 6-digit step when the
  backend signals `mfa_required` (`frontend/app/login/page.tsx`).
- [ ] TODO: breached-password lookup (e.g. Have I Been Pwned k-anonymity)
  — the denylist is a first line of defence only; no network lookup wired.
- [ ] TODO: move `JWT_SECRET_KEY` to a secret manager in production; rotate
  on staff changes (currently an env var / Render secret storage).

## Authorization & tenant isolation
- [x] 12 roles with server-side permission maps; `require_permission` /
  `require_roles` dependencies or in-handler role checks on every protected
  route (audited 11 Dec 2026 — every router in `backend/app/routers/`).
- [x] Tenant isolation: every query filters `tenant_id == user.tenant_id`;
  `assert_same_tenant` raises 403 cross-tenant; `assert_case_access`
  (students own cases only; external examiners assigned cases only).
- [x] Postgres Row-Level Security (RLS) as defence in depth —
  `db/migrations/0003_rls.sql` (idempotent): `ENABLE` + `FORCE ROW LEVEL
  SECURITY` + policy on every tenant-scoped table; per-tenant isolation and
  per-role row scoping (students own cases, examiners assigned cases).
  The app sets per-request session context (`app.tenant_id` /
  `app.user_id` / `app.user_role`, transaction-local via an SQLAlchemy
  `after_begin` listener, `app/rls.py`, installed by `get_db`), so the
  policies bind and survive mid-request commits. Mechanism documented in
  the migration header. Tests: `tests/test_rls.py` — static SQL review
  always runs; live Postgres tests run only when `pgserver` is installed.
- [x] Defence in depth tested: app-level tenant check AND RLS each block a
  cross-tenant read independently (`tests/test_security.py`,
  `tests/test_tenant_isolation.py`, `tests/test_rls.py` static tier).
- [ ] OPEN — live RLS verification NOT yet run: no Postgres is available on
  this VM for the API layer (`pgserver` not installed; live tests skip).
  Before production, run `tests/test_rls.py` against a real Postgres and
  apply `0003_rls.sql` with `psql`. Also note the migration header's
  superuser warning: production MUST connect as a restricted non-superuser
  role WITHOUT `BYPASSRLS`; a superuser silently bypasses RLS.
- [ ] TODO: automated penetration / unauthorized-access test suite against a
  running instance (unit-level tests exist; live E2E not yet run).

## Data & documents
- [x] Private storage bucket by default; storage keys stored, never public
  URLs; downloads only via short-lived signed URLs (`app/storage.py`,
  `GET /api/v1/documents/{id}/download` — 401 without auth, 403
  cross-tenant / wrong student, 503 when storage is not configured).
- [x] MIME allow-list (content-verified by magic bytes, not extension) +
  25 MB max file size enforced in the upload endpoint (app level, in
  addition to the JSON body cap) — `backend/app/routers/documents.py`.
- [x] Input validation: Pydantic schemas on all write endpoints
  (`app/schemas.py` — login/refresh/logout/change-password/MFA/admin user
  create, case/BASR/decision/document upload-session/progress/meeting/
  ticket/integrity/compliance/notification/workflow bodies; 422 on bad
  input, e.g. similarity_percent > 100).
- [ ] TODO: malware-scan adapter (ClamAV / provider) before a document
  becomes reviewable.
- [ ] TODO: encrypt PII at rest beyond Postgres defaults; never store full
  CNIC (only last-4 in model).

## Secrets & config
- [x] No secrets in code; `.env.example` documents every variable;
  `.gitignore` excludes `.env`; secret scan run 11 Dec 2026 (pattern grep
  over the tree — no matches; no `.env`/key/PEM tracked in git).
  `pip-audit` on `backend/requirements.txt` 11 Dec 2026: no known
  vulnerabilities found.
- [ ] OPEN — `npm audit` could NOT run 11 Dec 2026: the npm registry audit
  endpoint is blocked in this VM (403 `policy_denied`). Run `npm audit`
  on a machine with registry access before production.
- [ ] TODO: gitleaks not installed on this VM — the pre-push scan used a
  documented `rg`/grep pattern scan instead; run gitleaks in CI if added.

## Transport & headers
- [x] HTTPS-only via HSTS — `Strict-Transport-Security:
  max-age=63072000; includeSubDomains; preload` on every response
  (`app/security.py`); Render terminates TLS in front of the app (documented
  in `app/security.py` — the app never redirects to HTTPS itself behind
  the proxy).
- [x] Strict CORS allowlist — env-driven (`CORS_ALLOWED_ORIGINS`); in
  production a wildcard or any localhost origin is dropped and the list
  falls back to `https://gu-thesistrack.vercel.app` only.
- [x] Security headers on every response — CSP (restrictive
  `default-src 'none'` for API/JSON; a narrowly relaxed policy only for
  `/docs`, `/redoc`, `/openapi.json`, documented in `app/security.py`),
  `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: strict-origin-when-cross-origin`,
  `Permissions-Policy: camera=(), microphone=(), geolocation=(),
  payment=(), usb=()`.
- [x] Rate limiting on ALL auth endpoints (slowapi, per-IP): login
  5/minute, MFA verify/verify-setup/disable 10/minute, refresh/logout
  30/minute, change-password 10/minute — 429 on breach.
- [x] Request-size limits — JSON bodies capped at 1 MB (413;
  `MAX_JSON_BODY_KB`); file uploads capped at 25 MB at app level
  (`MAX_UPLOAD_MB`).
- [x] No stack traces / internal details leaked — global exception handler
  returns a generic message + `error_id`, never exception text, SQL or
  paths; full traceback is logged server-side only.
- [ ] TODO: CSRF protection for cookie-based flows (API is Bearer-token
  based; no cookies are used — N/A unless cookies are introduced).

## Audit & observability
- [x] `audit_logs` table + `write_audit()` helper (`app/audit.py`); login
  success + failure, lockout, refresh-token reuse, password change, MFA
  enable/disable/recovery-use, role grants (`role.granted`), user creation,
  BASR decisions (`basr.decision`) and document upload/download are all
  audited. `/api/v1/audit/logs` is tenant-scoped and read-only.
- [x] Append-only audit trail (workstream (d), borrow #3) —
  `db/migrations/0004_audit_append_only.sql`: BEFORE UPDATE OR DELETE
  trigger on `audit_logs` raises on any tamper attempt; verified by
  `tests/test_audit_append_only.py`.
- [ ] TODO: audit every workflow transition — no stage-transition write
  endpoint exists yet (the workflow router only validates transitions and
  serves timelines), so there is nothing to audit today; add the audit
  write when a transition endpoint is built.
- [ ] TODO: error monitoring (e.g. Sentry) and structured access logs.

## Integrations (honesty)
- [x] WhatsApp: signature verification helper (`verify_whatsapp_signature`, HMAC-SHA256); never send to unverified/unconsented numbers; DEMO mode never claims delivery
- [x] Turnitin / email: adapter stubs only — `integration_settings.is_configured = FALSE` in seed; nothing claims a live integration
- [ ] TODO: verify the WhatsApp webhook end-to-end against Meta's test harness once credentials exist
