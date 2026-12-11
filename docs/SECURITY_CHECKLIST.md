# Security Checklist — GU ThesisTrack

Status: **implemented in code** unless marked TODO. Re-run before any
production deployment; do not deploy with unchecked TODOs.

## Authentication & sessions
- [x] Passwords bcrypt-hashed via passlib (never plaintext) — `app/auth.py`
- [x] JWT (HS256) with expiry (default 60 min); malformed/expired tokens rejected
- [x] Login returns generic "Invalid email or password" (no user enumeration)
- [x] Password max 72 bytes (bcrypt limit) enforced at hashing time
- [ ] TODO: refresh-token rotation + revocation list (currently access-token only)
- [ ] TODO: account lockout / brute-force throttling on `/auth/login` (rate limiting not yet implemented — see below)
- [ ] TODO: MFA for admin / BASR Director roles

## Authorization & tenant isolation
- [x] 12 roles with server-side permission maps; `require_permission` / `require_roles` dependencies on every protected route
- [x] Tenant isolation: every query filters `tenant_id == user.tenant_id`; `assert_same_tenant` raises 403 cross-tenant
- [x] Row-level case access: students own cases only; external examiners assigned cases only (`assert_case_access`)
- [x] Tests: `tests/test_auth_rbac.py`, `tests/test_tenant_isolation.py` (47 tests total, all passing 11 Dec 2026)
- [ ] TODO: Postgres Row-Level Security (RLS) policies as a defence-in-depth layer on top of app-level checks
- [ ] TODO: automated penetration / unauthorized-access test suite against a running instance (unit-level tests exist; live E2E not yet run)

## Data & documents
- [x] Private storage bucket by default; storage keys stored, never public URLs
- [x] Document model carries MIME type + size for validation; signed-URL download is the documented pattern (frontend note)
- [ ] TODO: enforce MIME allow-list + max file size in the upload endpoint (endpoint not yet built — documents are modelled, upload route is a gap; see README § Partial)
- [ ] TODO: malware-scan adapter (ClamAV / provider) before a document becomes reviewable
- [ ] TODO: encrypt PII at rest beyond Postgres defaults; never store full CNIC (only last-4 in model)

## Secrets & config
- [x] No secrets in code; `.env.example` documents every variable; `.gitignore` excludes `.env`
- [x] Demo seed password is a bcrypt hash of a documented demo password — change before any real use
- [ ] TODO: move `JWT_SECRET_KEY` to a secret manager in production; rotate on staff changes

## Transport & headers
- [ ] TODO: enforce HTTPS + HSTS at the reverse proxy; the app itself serves HTTP (deployment concern)
- [ ] TODO: rate limiting (per-IP / per-user) — not implemented in this version
- [ ] TODO: CSRF protection for cookie-based flows (API is Bearer-token based; no cookies are used)
- [ ] TODO: security headers (CSP, X-Content-Type-Options, Referrer-Policy) via reverse proxy / middleware

## Audit & observability
- [x] `audit_logs` table + BASR decisions write an audit row; `/api/v1/audit/logs` is tenant-scoped and read-only
- [ ] TODO: audit every workflow transition, document download and role grant (currently BASR decisions only)
- [ ] TODO: error monitoring (e.g. Sentry) and structured access logs

## Integrations (honesty)
- [x] WhatsApp: signature verification helper (`verify_whatsapp_signature`, HMAC-SHA256); never send to unverified/unconsented numbers; DEMO mode never claims delivery
- [x] Turnitin / email: adapter stubs only — `integration_settings.is_configured = FALSE` in seed; nothing claims a live integration
- [ ] TODO: verify the WhatsApp webhook end-to-end against Meta's test harness once credentials exist
