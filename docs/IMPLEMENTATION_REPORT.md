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
