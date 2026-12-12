# GU ThesisTrack — Audit Round 2 + Security Check (12 Dec 2026)

Scope: full frontend demo-remnant sweep, full backend authorization/auth
sweep (all routers), secrets scan, dependency audit, live unauthenticated
checks. Base: remote head `28795662`. No secrets, passwords, hashes or
tokens appear in this report.

## Root cause: "Demo mode — local data" sidebar footer in live mode

`frontend/components/Shell.tsx` line 218 hardcoded the demo footer text.
Unlike the top banner it was **not** conditional on `isLiveBackend`, so it
rendered in every mode — including the live admin session in the user's
screenshot. It was also factually wrong about email (Resend verification
email is configured and proven). Fixed: footer is now mode-conditional —
live reads "Live pilot — real database. Email verification is on.
WhatsApp / Turnitin not configured yet." The "Signed in as Muh…" clipping
was the name span without wrapping; it now wraps (`break-words`).

## Demo remnants found and fixed

| # | Remnant | Fix |
|---|---------|-----|
| 1 | Shell sidebar footer hardcoded demo text (above) | Mode-conditional footer; name wraps |
| 2 | All 10 BASR compliance rules rendered "Source demo"; stray leading apostrophes in approvedBy/effectiveFrom (`frontend/lib/catalog.ts`) | `sourceRef: "GU-BASR/109/26"`, quotes stripped |
| 3 | Documents page claimed "uploaded to private storage" while storage is not configured | Honest copy: uploads content-verified, private storage not configured yet, uploads refused until it is |
| 4 | Landing claimed email not configured | Qualified: email verification codes work; notification email/WhatsApp not enabled |
| 5 | API docs called WhatsApp a "DEMO stub" | "WhatsApp is not configured yet — nothing is sent" |
| 6 | Live Docs mentioned the demo password | Clause removed |
| 7 | Terms/privacy/landing/login said accounts are admin-created / no student records | Updated to self-signup + admin-granted roles reality |
| 8 | Notifications subtitle assumed live mode unconditionally | Mode-conditional subtitle |
| 9 | Neither-mode (no API URL, demo flag unset) showed demo wording | Explicit "Backend not configured" banner/footer/badge |
| 10 | Expired access token restored a signed-in-looking shell with dead data | Restore requires valid access token or refresh token; API layer rotates refresh token once on 401 and retries |

Verified correctly gated (not live-visible): demo account pickers,
`demo123` paths, seed data pages (students/QA/examiner/BASR meetings
early-return in live mode), Shell demo switchers. Note: demo strings and
seed data still exist inside some JS route chunks (statically imported,
never rendered in live mode) — splitting those imports is a follow-up,
not a live-data leak. Production build (`NEXT_PUBLIC_API_URL` set, demo
flag unset) passes; `tsc --noEmit` passes.

Known remaining live-mode honesty gaps (follow-up, need API wiring):
several controls mutate local state only (admin workflow/policy toggles,
compliance toggle, case comments, BASR decision panel, case Advance,
notification mark-read/escalation, integrity "recorded" message) and
some copy claims audit-log recording for local-only actions. Dashboard
local counters and department breakdown (API does not expose department
yet) also need labelling/wiring.

## Security findings

### Critical

- **C1 — MFA challenge token was a valid access token.** The 5-minute
  MFA token carried the same claims as an access token and
  `get_current_user` never checked `purpose`/`type`, so it worked as a
  Bearer token (including admin endpoints) without TOTP. **Fixed:**
  tokens carry `type`; non-access tokens rejected in `get_current_user`
  and RLS context; regression test added.
- **C2 — Fail-open secrets/config.** `JWT_SECRET_KEY` defaulted to a
  repo-known dev value with no production guard; `DATABASE_URL`
  defaulted to local SQLite. **Fixed:** production refuses a default or
  <32-char JWT secret and refuses non-Postgres `DATABASE_URL`.
  `MFA_ENCRYPTION_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`,
  `STORAGE_BUCKET` added to `render.yaml` (sync:false). Boot does not
  yet require `MFA_ENCRYPTION_KEY` — set it in Render first, then
  enforce (follow-up).
- **C3 — RLS likely bypassed in production (inference, needs live DB
  verification).** Migration 0003 requires a restricted non-BYPASSRLS
  app role; no migration creates it, and login/refresh flows are
  incompatible with enforced RLS as written — yet live login works, so
  the app almost certainly connects as a role that bypasses RLS.
  App-level checks are therefore the real perimeter (and were hardened
  below). **Follow-up (dashboard/SQL):** run
  `SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user;` in
  the Supabase SQL Editor; create a restricted `thesistrack_app` role
  with least-privilege grants; set tenant context in
  login/refresh/logout/MFA paths; replace the `users_select`
  NULL-context exception with a security-definer lookup; test all auth
  flows under enforced RLS before switching the production connection.

### High

- **H1 — Default-allow case/document access.** Only students/examiners
  were restricted; supervisors, deans, CoE and no-role users could read
  cases/theses tenant-wide. **Fixed:** default-deny allowlist (owning
  student, assigned supervisor/co-supervisor/examiner, staff with
  `cases:read`); list endpoints scoped the same way; upload restricted;
  capabilities endpoint now requires case access (403, no metadata
  leak).
- **H2 — Default-allow progress/meetings/tickets/notifications/BASR
  decisions.** **Fixed:** default-deny scoping everywhere; BASR decision
  read requires `basr:read` or access to the underlying case;
  `decision_maker` is taken from the token, never caller-supplied;
  referenced case/meeting/agenda rows validated in-tenant.
- **H3 — Upload-session IDOR.** Any tenant user with a session UUID
  could read/upload/abort it; `storage_key` was exposed. **Fixed:**
  creator-or-admin only; `storage_key` removed from responses.
- **H4 — University admin could mint `super_admin`.** **Fixed:** only a
  super_admin may grant/create super_admin; self-removal of any admin
  role blocked; last-University-Admin protection; refresh tokens revoked
  on role change and on disable; upload-session cleanup tenant-scoped.
- **H5 — MFA enrolment replacement.** `POST /auth/mfa/setup` needed no
  password/TOTP and overwrote an enabled second factor. **Fixed:**
  password always required, current TOTP required when MFA is enabled,
  setup/rotation audit-logged. Privileged-role MFA is still
  enrolment-optional (`mfa_setup_required` flag) — enforcing enrolment
  for admin/BASR/ORIC is a product decision for the user (follow-up;
  do not lock the admin out unexpectedly).
- **H6 — Rate limiting behind proxy.** slowapi keys on remote address;
  forwarded-IP trust was not configured, so clients behind Render's
  proxy may share one bucket (global lockout DoS). **Fixed in code:**
  `--proxy-headers --forwarded-allow-ips='*'` in `render.yaml` and
  Dockerfile. **Follow-up:** the live Render service was created
  manually, so confirm the dashboard start command matches; per-account
  counters in shared storage and limits on write/upload/send endpoints
  remain follow-ups.
- **H7 — Self-signup abuse.** Re-registering an unverified email
  overwrote name/password (pre-hijacking), had no cooldown, and reset
  the 5-try verification cap. **Fixed:** re-register never overwrites
  name/password, honours the 60s cooldown, and attempts are preserved
  across re-issues within 24h. Per-email daily send cap and CAPTCHA
  remain follow-ups (shared Resend quota: 100/day, outreach capped at
  80/day by user rule).

### Medium

- **M1** MFA failures now count toward account lockout. TOTP replay
  within the ±1 step window and MFA-token reuse remain follow-ups.
- **M2** Refresh now checks verified/not-deleted/tenant match. Access
  tokens are still not revalidated against the DB (15-minute window);
  absolute refresh-family lifetime cap is a follow-up.
- **M4** Notification email restricted to existing tenant users (no
  arbitrary external sends through the university identity); in-app send
  now persists a row + audit instead of claiming storage; WhatsApp send
  audit-logged. Webhook-verify helper and send rate limits: follow-up.
- **M5** Direct document upload now runs the ZIP-safety check; storage
  errors are generic. AV scanning, quotas: follow-up.
- **M6** Tokens live in `sessionStorage` (XSS would exfiltrate the
  refresh token). No `dangerouslySetInnerHTML`/`innerHTML` exists in
  the frontend, so current XSS surface is small. Proper fix (HttpOnly
  refresh cookie + CSRF, access token in memory) is a follow-up design
  change; frontend CSP added this round reduces the risk.
- **M7** Login email normalised to lowercase; dummy bcrypt verify for
  unknown emails (timing). Distinct lockout/unverified responses and
  targeted-lockout DoS remain accepted trade-offs/follow-ups.
- **M8** Validation errors no longer echo submitted values (passwords
  were reflected in 422 `input`). Schema bounds/admin-created-user
  forced password change: follow-up.
- **M9/M10/M11/M12** RLS policy quality (roles/permissions tables,
  tenant-only policies, profile columns without DB FK/CHECK), audit
  gaps (logout/refresh/case-create/etc.), avatar polyglot/EXIF and
  admin-list avatar payload size, unbounded list endpoints and
  un-rate-limited compliance/integrity analysis: documented follow-ups.

### Low / info

- Public `/docs`, `/redoc`, `/openapi.json` in production — **fixed**
  (disabled when `ENVIRONMENT=production`).
- Frontend had **no** security headers live — **fixed** in
  `next.config.ts` (CSP, HSTS, X-Frame-Options DENY, nosniff,
  Referrer-Policy, Permissions-Policy). Verify live after deploy.
- CORS methods/headers were wildcard (origins were correctly
  allowlisted) — **fixed** to explicit methods + Authorization/
  Content-Type.
- JSON body cap bypass via chunked encoding / `+json` — **fixed**
  (streaming cap with replay).
- Demo seed SQL contains known demo credentials — never apply to
  production (standing rule). `db/schema.sql` is stale; do not
  provision from it.
- Loose Python dependency ranges, pytest in prod requirements,
  container runs as root, no Python lockfile/hashes — follow-up.

### Already correct (verified)

Bcrypt + strong password policy; HS256 pinned, 15-minute access tokens;
opaque hashed refresh tokens with rotation + reuse family revocation;
login lockout 5→15min; unverified signup cannot log in; student-only
self-signup; verification codes salted-hash/expiry/attempt cap/
constant-time compare; every non-auth endpoint requires auth; profile
PATCH own-only with faculty/department validation; upload content
sniffing + staged verification + signed URLs; avatar type/magic/size
validation (no SVG); no raw SQL interpolation; no eval/exec/subprocess/
pickle; backend security headers strong; production CORS allowlist;
generic 500s; append-only audit trigger; outbox dedup.

## Secrets & dependencies

- Repo secret scan (147 text files): **zero** real secrets. Only
  `docs/.env.example` placeholders; `.env` gitignored; frontend bundle
  exposes only `NEXT_PUBLIC_API_URL` / `NEXT_PUBLIC_DEMO_MODE`.
- Backend `pip-audit` (fresh resolution, 49 deps): **no known
  vulnerabilities**. Caveat: unpinned ranges mean the live Render
  environment may differ — pin/hash dependencies (follow-up).
- Frontend `npm audit`: **could not run — not clean, unknown.** Exact
  error: `403 Forbidden - POST https://registry.npmjs.org/-/npm/v1/security/audits/quick - policy_denied`.
  Re-run from an unrestricted network (follow-up).

## Live unauthenticated checks (12 Dec 2026, pre-deploy baseline)

- `GET /health` 200 (status ok, database ok); `GET /` 200.
- 20 protected GET endpoints all returned **401**, no exceptions.
- `/docs`, `/redoc`, `/openapi.json` were public 200 (fixed this round;
  verify after backend redeploy).
- Backend headers: HSTS, strict CSP, X-Frame-Options DENY, nosniff,
  Referrer-Policy, Permissions-Policy all present.
- Frontend headers: HSTS only (fixed this round; verify after deploy).
- CORS: foreign-origin preflight 400 with no ACAO; Vercel-origin
  preflight 200 with exact ACAO + credentials.
- Rate limits: fake-email probes returned 422/401; 429 not
  live-verified (code/tests assert the limiter path). No admin or
  real-email login was attempted.

## Dashboard / infra follow-ups (exact steps)

1. **Supabase:** check `rolbypassrls` (C3); create restricted app role;
   confirm private storage bucket exists; set `SUPABASE_URL` +
   `SUPABASE_SERVICE_ROLE_KEY` in Render to enable document storage.
2. **Render:** set `MFA_ENCRYPTION_KEY` (Fernet key) — then enforce it
   at boot in code; confirm start command includes
   `--proxy-headers --forwarded-allow-ips='*'`; confirm
   `ENVIRONMENT=production` so API docs stay disabled.
3. **WhatsApp:** Meta business verification + business number +
   approved templates before any send is claimed.
4. **Turnitin:** institutional Ghazi University agreement required;
   never claim similarity results without it.
5. **Dependencies:** `npm audit` from unrestricted network; pin/hash
   Python deps; move pytest to dev requirements.
6. **Product decisions:** enforce MFA enrolment for privileged roles;
   wire local-only controls to the API (BASR decisions, stage
   transitions, comments, mark-read) or label them not-yet-connected.
