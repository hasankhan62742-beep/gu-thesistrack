# Implementation Report — Making ThesisTrack Real

Status: backend code is production-ready; **deployment is blocked on two
dashboard steps the agent cannot do from this VM** (Supabase project
creation + Render service creation). Everything below is prepared so each
step is a single copy-paste / click sequence. No secrets are in this file.

## 1. What changed in this pass (committed, see git log)

- `backend/app/main.py` — CORS now reads `CORS_ALLOWED_ORIGINS` (comma-
  separated env var) instead of hardcoded `http://localhost:3000`;
  `GET /health` now pings the database and returns
  `{"status":"ok","service":"gu-thesistrack","version":"0.1.0","database":"ok"}`
  (503 + `{"status":"error","database":"unavailable"}` when the DB is down).
- `backend/app/database.py` — a bare `postgresql://` DSN (as Supabase hands
  out) is normalized to `postgresql+psycopg://`, so a pasted Supabase DSN
  works verbatim.
- `backend/app/services/notifications.py` — `send_email` in live mode with
  `EMAIL_PROVIDER=resend` now really sends via the Resend API
  (`POST https://api.resend.com/emails`, `RESEND_API_KEY` + `EMAIL_FROM` env),
  records the provider message id, and records `failed` (never claims a
  send) on any rejection or network error. Demo behaviour unchanged when
  unconfigured.
- `backend/render.yaml` — Render Blueprint for the API service
  (`gu-thesistrack-api`, Python 3.12, root `backend/`,
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/health`).
  Secrets are `sync: false` — set them in the dashboard.
- `backend/scripts/seed_prod.py` — production seed: creates ONLY tenant
  `Ghazi University` (slug `ghazi-university`, `is_demo=false`), the 12
  system roles, and ONE `university_admin` user. Reads `ADMIN_EMAIL` /
  `ADMIN_NAME` / `ADMIN_PASSWORD` from the environment; the password is
  never printed, logged, or written to a file. Idempotent for tenant +
  roles; refuses to overwrite an existing admin user. **Never run
  `db/migrations/0002_seed_demo.sql` into production.**

## 2. Blocker A — Supabase project (parent / browser step)

The stored Supabase Management API token is dead: a live read on
2026-12-11 returned **HTTP 401 Unauthorized** (token was scoped to org
`hasankhan62742-beep's Org` + project `officerpath-ai` only and expired
~26 Nov 2026). It cannot create a project, and it must NOT be used to
reuse `officerpath-ai` — ThesisTrack gets its own project.

Dashboard steps (user's saved Supabase login in the browser):
1. https://supabase.com/dashboard -> New project.
2. Name: `thesistrack`. Region: **Singapore** (closest to Pakistan).
3. Database password: generate a strong one in the dashboard (or
   `openssl rand -base64 24`); store it in the password manager — it is
   needed for the connection string and is never pasted in chat.
4. After creation, open Project Settings -> Database -> Connection string,
   copy the **pooler** DSN (port 6543, `postgres.<ref>` user) if shown,
   otherwise the direct DSN; append `?sslmode=require` if not present.
   Hand the DSN to the coordinator (NOT in a public channel) — it is a
   secret.
5. Then run migration 0001 ONLY (from this VM, once the DSN exists):
   `psql "<DSN>" -v ON_ERROR_STOP=1 -f db/migrations/0001_initial.sql`
   Verify: `psql "<DSN>" -c "SELECT count(*) FROM tenants;"` -> 0 rows.
   **Never run `0002_seed_demo.sql` against this database.**

## 3. Blocker B — Render service (parent / browser step)

No Render API key, CLI, or connector exists on this VM (checked
2026-12-11), so the service must be created in the dashboard.
Option A (preferred): Dashboard -> New -> Blueprint -> connect repo
`hasankhan62742-beep/gu-thesistrack` -> Blueprint file `backend/render.yaml`.
Option B: New -> Web Service -> same repo, Root Directory `backend`,
Build Command `pip install -r requirements.txt`, Start Command
`uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Python 3.12,
Health Check Path `/health`.
Env vars (dashboard, never in code):
- `DATABASE_URL` = Supabase DSN from step 2 (pooler if available)
- `JWT_SECRET_KEY` = strong random (`openssl rand -base64 48`)
- `ENVIRONMENT` = `production`
- `NOTIFICATION_MODE` = `demo` (flip only after the email test in §5)
- `CORS_ALLOWED_ORIGINS` = `https://gu-thesistrack.vercel.app`
- `EMAIL_PROVIDER` = `resend`, `EMAIL_FROM` = `hello@abdulqadeerml.com`
- `RESEND_API_KEY` = (see §5; leave unset until then)

## 4. Production seed (runs once the DSN exists)

From this VM (or Render Shell), with the production `DATABASE_URL`:
```
export ADMIN_EMAIL='admin@gudgk.edu.pk'   # override if GU gives another address
export ADMIN_NAME='GU ThesisTrack Admin'
export ADMIN_PASSWORD="$(openssl rand -base64 24)"   # capture it NOW; it is shown nowhere else
python backend/scripts/seed_prod.py
```
Store the generated password in the Render secret store / hand it to the
admin through a secure channel. Then verify login (see §6).

## 5. Email (Resend) — verified account, backend send pending deploy

- Resend account is proven live: the connector's Sending-only API key
  returned `401 "This API key is restricted to only send emails"` on a
  read (2026-12-11) — per Resend's own semantics that proves the key is
  real and correctly placed. The key value itself cannot be read out of
  the connector (by design), so the **parent must create/copy a key at
  https://resend.com/api-keys and paste it into Render as `RESEND_API_KEY`**.
  Verified sender on the account: `hello@abdulqadeerml.com`
  (domain `abdulqadeerml.com` is DKIM-verified in Resend).
- After deploy, send ONE real test email via the backend (live mode,
  `EMAIL_PROVIDER=resend`) to `sahillaghari62742@gmail.com` and confirm
  delivery in that mailbox. Only after that delivery is confirmed may
  `NOTIFICATION_MODE` be flipped to `live` for email. Until then email
  stays DEMO (`simulated`, never claimed sent).
- Later: verify a GU sender domain (e.g. `noreply@gudgk.edu.pk`) in
  Resend and switch `EMAIL_FROM` — GU-branded mail should not come from
  `abdulqadeerml.com` long-term.

## 6. Live verification checklist (run after deploy)

Backend URL: `https://<render-service>.onrender.com` (fill in after step 3).
- `GET /health` -> 200 `{"status":"ok", ... "database":"ok"}`
- `GET /api/v1/research-cases` (no token) -> **401**
- `POST /api/v1/auth/login` with the real admin -> **200** + JWT
- `GET /api/v1/research-cases` (admin token) -> **200**, empty list `[]`
- Cross-tenant request (token from another tenant) -> **403**
- Frontend: set Vercel `NEXT_PUBLIC_API_URL` to the Render URL (workstream b).

## 7. What is REAL vs still DEMO / stubbed

- REAL (after steps 2–4 + §6): Supabase Postgres, migration 0001 schema,
  tenant `ghazi-university`, real JWT login, app-level tenant isolation.
- DEMO until §5 test passes: email (adapter implemented, key not yet in Render).
- STUBBED / NOT ATTEMPTED (see §8): WhatsApp, Turnitin.

## 8. WhatsApp + Turnitin — stay DEMO (is_configured=FALSE)

### WhatsApp (Meta WhatsApp Business Cloud API)
Current state: adapter exists, `WHATSAPP_ACCESS_TOKEN` /
`WHATSAPP_PHONE_NUMBER_ID` unset, so every WhatsApp send is recorded
`simulated` and delivery is never claimed. Next actions (owner: user):
1. Meta Business verification for the GU / Qadeer Automations business
   (business.facebook.com -> Business Settings -> Business Info -> Start
   verification; needs business documents).
2. Get a WhatsApp Business number (new number or migrate an existing one)
   and register it in the WhatsApp Business Platform; create a WhatsApp
   Business App and note `WHATSAPP_PHONE_NUMBER_ID` + a permanent
   access token.
3. Create the message templates ThesisTrack needs (stage updates,
   BASR decisions, viva schedules) and get them approved by Meta.
4. Set the four `WHATSAPP_*` env vars in Render, flip
   `NOTIFICATION_MODE=live`, send one test message to a consented,
   verified number and confirm delivery before telling any scholar it
   is live.

### Turnitin (similarity / integrity checking)
Current state: adapter stub only (`TURNITIN_API_KEY` /
`TURNITIN_BASE_URL` unset); the integrity engine runs local heuristics
only and never claims a Turnitin result. Next actions (owner: GU):
1. GU needs an institutional Turnitin agreement / licence — Turnitin
   does not sell single-user API access for this use.
2. Once GU has an account, obtain API credentials from the Turnitin
   administrator and the correct base URL for GU's Turnitin region.
3. Implement the Turnitin submission/retrieval calls in
   `backend/app/services/integrity.py`, run one real submission against
   a test document, and confirm the similarity report round-trips
   before marking it configured.

## 12. Triple Security Layers (workstream (c), 11 Dec 2026)

Implemented, tested locally with TestClient + SQLite (no Postgres on this
VM — see open items). Full item-by-item status:
`docs/SECURITY_CHECKLIST.md`.

### What the previous security agent had already built (verified, not assumed)
`backend/app/security.py` (headers, HSTS, CORS tightening, 1 MB JSON cap,
generic 500 handler), `backend/app/auth.py` (bcrypt, 15-min JWT, refresh
rotation + family revocation, lockout constants), `backend/app/mfa.py`
(TOTP + Fernet-encrypted secrets + hashed recovery codes),
`backend/app/passwords.py` (12-char mixed-class + denylist policy),
`backend/app/rls.py` (per-request RLS context), `backend/app/audit.py`,
`db/migrations/0003_rls.sql` (RLS on every tenant-scoped table),
`backend/app/routers/auth.py` (login/lockout/MFA/refresh/logout/
change-password), `tests/test_security.py` (22 tests), `tests/test_rls.py`
(static tier + live tier that skips without `pgserver`). Workstream (b)
committed these modules in `d9f307e` because `main`/`auth` import them.
This workstream verified each one by reading it and running its tests,
and finished the remaining gaps below.

### Finished by this workstream
- **Router audit**: every route in all 16 routers checked for a role or
  permission dependency or an in-handler tenant/row check. No route was
  missing a check except one latent bug, fixed here:
  `GET /research-cases` filtered students by the raw JWT `student_id`;
  a token without it degraded to a `student_id IS NULL` filter, so an
  older-token student silently saw an empty list instead of their own
  cases. (No leak was possible: `student_id` is `NOT NULL` in both the
  model and migration 0001, so the `IS NULL` filter could only ever
  return zero rows.) It now resolves the student id from the DB
  (`resolve_student_id`) and returns `[]` when unresolvable (fail
  closed) — same pattern the meetings/progress routers already use.
  Verified on the mine-only tree: token without `student_id` → own
  case only; unresolvable student → `[]`.
- **`docs/SECURITY_CHECKLIST.md` rewritten** to the verified state (was
  stale: still listed JWT 60 min, refresh rotation / lockout / MFA /
  RLS / headers / rate limiting as TODO although the code implemented
  them). Every item now says DONE vs OPEN with the file that proves it.
- **Secret scan**: pattern grep over the tree — no matches; no `.env`,
  key or PEM tracked in git (only placeholder `docs/.env.example`).
- **Dependency audit**: `pip-audit` on `backend/requirements.txt` —
  no known vulnerabilities found. `npm audit` could NOT run: the npm
  registry audit endpoint is blocked in this VM (403 `policy_denied`);
  run it on a machine with registry access before production.
- **Verification**: `tests/test_security.py` 22 passed (TestClient +
  SQLite); frontend `npm run build` passes. Full backend suite
  (141 collected): **136 passed, 1 failed, 4 skipped** in 540.58 s.
  The 1 failure is `test_capabilities.py::
  test_student_on_anothers_case_sees_submit_blocked` — pre-existing in
  workstream (d)'s capabilities area, verified failing on the pristine
  tree with this workstream's change stashed (a student on another
  student's case sees `view_case` in the capabilities *advisory*
  response; the enforcing `GET /research-cases/{id}` still returns 403,
  verified in `test_security.py`). The 4 skipped are the live-Postgres
  RLS tests (`pgserver` not installed on this VM).

### 12.1 Security smoke-test outcomes (local, TestClient + SQLite)
| Check | Expected | Observed |
|---|---|---|
| Cross-tenant read (`GET /research-cases/case-1`, other tenant) | 403 | 403 |
| Same-tenant other student's case | 403 | 403 |
| Unauthenticated (`GET /research-cases`, document download) | 401 | 401 |
| Wrong role (student `POST /admin/users`, student notification send, student similarity-report create) | 403 | 403 |
| Rate limit (6 rapid failed logins) | 429 | 429 |
| Lockout (5 failed logins, then correct password) | 423 | 423, still locked; 200 after lock expiry simulated |
| Expired token / forged token (wrong secret) | 401 | 401 |
| Access-token lifetime | 900 s (15 min) | 900 s |
| Refresh rotation (old token single-use; reuse revokes family) | 401 on reuse + family dead | 401 on reuse; replacement token also 401 after family revoke |
| Logout revokes refresh token | 401 on refresh after logout | 401 |
| Private download, no auth / wrong tenant / wrong student | 401 / 403 / 403 | 401 / 403 / 403 (owner → 503 storage-not-configured, never a fake URL) |
| MFA-enforced role login without TOTP | 401 `mfa_required`, no tokens | 401 `mfa_required`, no `access_token` |
| MFA login with wrong TOTP | 401 | 401 |
| MFA login with valid TOTP (direct + `/mfa/verify` challenge) | 200 | 200 |
| MFA enrolment (setup → verify-setup → next login challenges; recovery code works once, then spent) | as described | as described |
| Student login | 200, `mfa_setup_required: false` | 200, `mfa_setup_required: false` |
| Security headers on every response (HSTS incl. subdomains, DENY, nosniff, Referrer-Policy, Permissions-Policy, CSP) | present | present |
| JSON body > 1 MB | 413 | 413 |
| Generic 500 (exception text / SQL / paths) | generic + `error_id`, nothing leaked | generic + `error_id`, no leak |
| Production CORS (`*`, localhost dropped) | only Vercel origin | only `https://gu-thesistrack.vercel.app` |
| Weak password at registration / change-password | 422 | 422 |
| Change-password revokes all sessions | old refresh 401, old password 401 | 401 / 401 |
| Login success + failure audited; role grant audited | rows present | `auth.login_success`, `auth.login_failure`, `user.created`, `role.granted` |

### Still open (not claimed as done)
- **Live RLS verification**: `tests/test_rls.py` live tier skips without
  `pgserver`; no Postgres on this VM. Run it against real Postgres and
  apply `0003_rls.sql` before production. Production must connect as a
  restricted non-superuser role WITHOUT `BYPASSRLS` (a superuser silently
  bypasses RLS — documented in the migration header).
- **Live Postgres / Render deploy verification**: backend is not deployed
  yet; all checks above are local TestClient + SQLite.
- **`npm audit`**: blocked by registry policy in this VM (see above).
- **HIBP breached-password lookup**: denylist only, no network lookup.
- **Malware scan** for uploads; **Sentry / structured access logs**;
  **live E2E penetration test** against a running instance.
- **Workflow-transition audit**: no stage-transition write endpoint
  exists yet, so there is nothing to audit; add the audit write when
  one is built.
- No claim is made that the system is "unhackable" — only what was
  tested above, on SQLite, is asserted.
