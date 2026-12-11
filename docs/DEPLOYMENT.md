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
This repo ships plain-SQL migrations (`db/migrations/0001_initial.sql`,
`0002_seed_demo.sql`) generated from the SQLAlchemy models. Alembic is in
`requirements.txt` for the next step: initialise it (`alembic init`) and
autogenerate future revisions from `app/models.py` — do not hand-edit
`0001_initial.sql` after it has run anywhere.

## 6. Frontend
Build the Next.js app per `frontend/ARCHITECTURE.md`, point
`NEXT_PUBLIC_API_URL` at this API, and deploy it separately (Vercel or the
same host behind the proxy). The demo artifact is a static preview only.
