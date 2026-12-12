# Deployment — GU ThesisTrack

## 1. Prerequisites
- Python 3.12+, PostgreSQL 15+ (or Docker)
- A domain + TLS certificate (production), a secret manager for `JWT_SECRET_KEY`

## 2. Local (SQLite, fastest)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../docs/.env.example .env        # edit JWT_SECRET_KEY
uvicorn app.main:app --reload
# http://localhost:8000/docs  |  health: GET /health
```

## 3. Local with Postgres (Docker)
```bash
cp docs/.env.example .env           # set POSTGRES_PASSWORD + JWT_SECRET_KEY
docker compose -f docs/docker-compose.yml up --build
psql "postgresql://thesistrack:<pw>@localhost:5432/thesistrack" -f db/migrations/0001_initial.sql
psql "postgresql://thesistrack:<pw>@localhost:5432/thesistrack" -f db/migrations/0002_seed_demo.sql
```

## 4. Production checklist
1. `ENVIRONMENT=production`, `NOTIFICATION_MODE=demo` until WhatsApp/email
   credentials are verified (never flip to `live` untested).
2. Strong random `JWT_SECRET_KEY` from the secret manager; rotate on staff changes.
3. Postgres: managed instance, automated backups + PITR, RLS policies (see
   SECURITY_CHECKLIST.md — RLS is a TODO, app-level isolation is live).
4. Run migrations (0001, then 0002 only for a demo tenant — **never** seed
   demo data into a production tenant).
5. Reverse proxy (Caddy/Nginx) terminating TLS, HSTS, rate limiting.
6. Health check: `GET /health` must return `{"status":"ok"}`.
7. Smoke test: login as a demo admin, list cases, run `/compliance/run`,
   confirm a cross-tenant request returns 403.
8. Set up error monitoring + log shipping before go-live.

## 5. Migrations
This repo ships plain-SQL migrations in `db/migrations/` (0001 initial,
0003 RLS, 0004 audit append-only, 0005 outbox, 0006 upload sessions,
0007 email verification, 0008 user profiles, 0009 BASR/workflow wiring;
0002 is the demo seed — never in production). They are idempotent and
run in order in the Supabase SQL Editor. **After deploying code that
adds a migration, run that migration before using the new feature** —
until then the affected endpoints return an honest 503 ("database
migration has not been applied yet") and login keeps working.
Migration 0009 (BASR decisions + stage transitions + comments) must be
run for those features to work live.

## 6. Frontend
Build the Next.js app per `frontend/ARCHITECTURE.md`, point
`NEXT_PUBLIC_API_URL` at this API, and deploy it separately (Vercel or the
same host behind the proxy). The demo artifact is a static preview only.

## 7. Migration 0012 + seal + RLS app-role switch-over (12 Dec 2026)
After this code deploys, in order:
1. Supabase SQL Editor (project `thesistrack`): run
   `db/migrations/0012_examination_seal_rls.sql` whole, once (idempotent).
   Verify: `SELECT tablename FROM pg_tables WHERE schemaname='public'
   AND rowsecurity=false;` returns 0 rows.
2. Render env: set `SEAL_HMAC_KEY` to a long random value (dashboard
   only, never in the repo). Until set, BASR/viva records show
   "seal not configured" honestly; records sealed later chain from the
   first sealed record. Rotating the key makes older seals unverifiable
   — do not rotate without a plan.
3. RLS app role: in the SQL Editor set a password for the restricted
   role (never in chat/repo): `ALTER ROLE thesistrack_app PASSWORD
   '<generated>';` Then on Render update `DATABASE_URL`: username
   `thesistrack_app.vezslvrrsrpcqruizwhk` on the pooler host, new
   password. Redeploy, then verify: `/health` ok, admin login works,
   one write (e.g. a case comment) succeeds, refresh-token rotation
   works. The app code works under both the old `postgres` connection
   and `thesistrack_app`; only the latter actually enforces RLS.
4. Notification email: flip `NOTIFICATION_MODE=live` on Render only
   deliberately, then drain once from Admin → Integrations → outbox
   with one test message. Notification email shares the Resend daily
   quota with verification codes (outreach cap 80/day, ≥20 reserved).

## 8. Migration 0013 + RLS switch retry (12 Dec 2026)
The first thesistrack_app switch was rolled back: login returned 401
for correct credentials. Root cause: the bootstrap policies tested
`current_setting('app.tenant_id', true) IS NULL`, but the pooled
connection presents an unset GUC as '' (empty string), so the login
lookup matched zero rows. Fix, in order:
1. Supabase SQL Editor: run
   `db/migrations/0013_rls_bootstrap_empty_context.sql` whole, once
   (idempotent; safe while still on the postgres connection).
2. SQL Editor: set a FRESH password for thesistrack_app
   (`ALTER ROLE thesistrack_app PASSWORD '<generated>';` — dashboard
   only, never chat/repo; do not reuse the failed attempt's password).
3. Render: update DATABASE_URL username to
   `thesistrack_app.vezslvrrsrpcqruizwhk` (same pooler host/port/db)
   with the fresh password; redeploy.
4. Verify: `/health` ok, admin login works, one write (case comment)
   succeeds, refresh rotation works, a failed login still returns 401
   (not 500).
Rollback if login breaks again: reset the postgres role password in
the SQL Editor, point DATABASE_URL back to
`postgres.vezslvrrsrpcqruizwhk` with it, redeploy, verify login.

## 9. Brevo primary email, Resend fallback (12 Dec 2026)
Resend's free quota (100/day, shared with outreach + other projects)
exhausted on 12 Dec 2026 and signup verification codes silently
failed. ThesisTrack email now sends via Brevo first (300/day free,
separate quota) and falls back to Resend automatically on any
failure; override with `EMAIL_PROVIDER_ORDER="resend,brevo"`. A
provider without its API key is skipped. Applies to auth codes,
password reset, and outbox-drained notification email. Sender shows
as "GU ThesisTrack" <thesistrack@abdulqadeerml.com> on both providers.
To enable Brevo:
1. Create the Brevo account and verify the sender domain
   `abdulqadeerml.com` in Brevo (add the DKIM/SPF DNS records Brevo
   shows, in Cloudflare) — Brevo will not send from
   `thesistrack@abdulqadeerml.com` until the domain is verified there.
2. Set `BREVO_API_KEY` on the Render service (dashboard only, never
   in the repo or chat) and `EMAIL_FROM=thesistrack@abdulqadeerml.com`
   (update it if it still says hello@; code works either way).
3. Verify with one test signup code; the send detail records which
   provider delivered (and "fallback" when the second was used).
