# GU ThesisTrack — Research Lifecycle & Thesis Governance SaaS

> **From Research Proposal to Degree — Every Stage, Accountable and Traceable.**
>
> Multi-tenant platform digitising the MS/MPhil/PhD thesis lifecycle.
> First tenant: **Ghazi University, Pakistan** (configurable; other
> universities are tenants, not code changes).
>
> **Status: backend + database + services + tests, v0.1.0 (11 Dec 2026).**
> The production Next.js frontend is **not** in this repo — see
> `frontend/ARCHITECTURE.md`. A separate static demo artifact exists for
> preview. **All data in this repo is fictional and DEMO-labelled.**
> No real student records, no real university approvals.

## What this repo contains

| Area | Location |
|---|---|
| FastAPI backend (JWT + RBAC + tenant isolation) | `backend/app/` |
| SQLAlchemy models (50 tables) | `backend/app/models.py` |
| Pydantic schemas | `backend/app/schemas.py` |
| Workflow engine (28 stages) | `backend/app/services/workflow.py` |
| BASR compliance rule engine (10 rules, GU-BASR/109/26) | `backend/app/services/compliance.py` |
| Integrity / citation assistant | `backend/app/services/integrity.py` |
| Notification engine (in-app real; email/WhatsApp adapters) | `backend/app/services/notifications.py` |
| PostgreSQL schema + migrations + DEMO seed | `db/` |
| Tests (pytest) | `tests/` |
| API spec, security checklist, deployment | `docs/` |
| Frontend architecture note + typed API client stub | `frontend/` |

## Architecture

```
Next.js frontend (separate) ──HTTPS──> FastAPI (/api/v1, JWT Bearer)
                                          ├─ routers: auth, cases, workflows,
                                          │   basr, compliance, integrity,
                                          │   examiners, viva, notifications,
                                          │   analytics, admin, audit
                                          ├─ services: workflow, compliance,
                                          │   integrity, notifications
                                          └─ SQLAlchemy ──> PostgreSQL 15+
                                              (SQLite file for local dev only)
```

**Core principle:** every research case has a clear status, responsible
person, timestamp, required action, deadline and verifiable history.
Authorization is enforced server-side; frontend role checks are cosmetic.
Tenant isolation is enforced on every query (`tenant_id`) plus
`assert_same_tenant` / `assert_case_access` (students: own cases only;
external examiners: assigned cases only).

**Honesty rules built in:**
- Compliance score is an *informational indicator only* — never an official
  approval; human verification is required (`human_verified` on checks).
- BASR decisions are recorded by humans only — there is no auto-approve path.
- Integrity flags are pre-submission assistance, never misconduct findings;
  a similarity % never determines plagiarism.
- WhatsApp/email/Turnitin are **adapter stubs in DEMO mode**: messages are
  recorded as `simulated` and delivery is never claimed; WhatsApp refuses
  unverified / non-consented numbers, and webhook signatures are verified
  with HMAC-SHA256. `integration_settings` seed rows are `is_configured=FALSE`.
- Analytics are computed from stored records only — empty DBs return zeros,
  never fabricated numbers.
- Rules that are inactive / unapproved / lack evidence return
  **Not Configured**, never an invented requirement.

## Quick start

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../docs/.env.example .env        # set JWT_SECRET_KEY
uvicorn app.main:app --reload       # http://localhost:8000/docs
```

With Postgres (Docker):

```bash
cp docs/.env.example .env
docker compose -f docs/docker-compose.yml up --build
psql "$DATABASE_URL" -f db/migrations/0001_initial.sql
psql "$DATABASE_URL" -f db/migrations/0002_seed_demo.sql   # demo data only
```

## Database setup / migrations

- `db/schema.sql` — full PostgreSQL DDL, generated from `app/models.py`
  (50 tables, PKs/FKs/unique constraints/indexes, `tenant_id` everywhere
  tenant-scoped, soft-delete via `deleted_at`).
- `db/migrations/0001_initial.sql` — same schema as the initial migration.
- `db/migrations/0002_seed_demo.sql` — DEMO seed: 1 tenant (Ghazi
  University), 4 faculties, 27 departments (the real GU structure per
  gudgk.edu.pk), 6 programs, 25 fictional
  scholars, 8 fictional supervisors, 15 cases across workflow stages,
  1 BASR meeting + decision, 10 compliance rules, sample notifications.
  The former fictional "Linguistics" department does not exist at GU:
  its 4 demo scholars, 1 demo supervisor and their cases moved to the
  real Department of English (Faculty of Arts). The 21 departments
  beyond the original 6 hold no demo students or cases.
  Verified counts after seeding (SQLite validation harness, 11 Dec 2026):
  faculties 4, departments 27, programs 6, students 25, supervisors 8,
  cases 15, workflow stages 28, compliance rules 10, users 35.
- Regenerate the schema after model changes:
  `python /tmp/gen_db.py` is **not** shipped; regenerate with
  `sqlalchemy.schema.CreateTable` against the PostgreSQL dialect from
  `app/models.py` (see `db/schema.sql` header), or adopt Alembic
  (in `requirements.txt`) for future revisions.

## Demo accounts (seeded, DEMO only)

Password for **every** seeded user: `DemoPass123!` (stored as a bcrypt hash
in the seed; change before any real use).

| Account | Email | Role |
|---|---|---|
| University Admin | `admin-demo@gu-thesistrack.test` | university_admin |
| BASR Director | `basr-demo@gu-thesistrack.test` | basr_director |
| Supervisor *i* (1–8) | `sup<i>-demo@gu-thesistrack.test` | supervisor |
| Student *i* (1–25) | `stu<i>-demo@gu-thesistrack.test` | student |

Login: `POST /api/v1/auth/login` → Bearer JWT. Unauthenticated requests
return 401 (verified live against the running app, 11 Dec 2026).

## Tests

```bash
cd backend && pip install -r requirements.txt
pytest ../tests -q        # or: pytest -q  (from repo root, see pytest.ini)
```

**Result, 11 Dec 2026: 47 passed, 0 failed** (run in a fresh venv:
`pytest tests/ -q` → `47 passed in 6.49s`).

| File | Covers |
|---|---|
| `tests/test_auth_rbac.py` | bcrypt hashing, JWT round-trip/tamper, 12-role RBAC |
| `tests/test_tenant_isolation.py` | cross-tenant 403, student own-case only, examiner assigned-only |
| `tests/test_workflow.py` | 28 stages, no-skipping, required docs, deadlines, escalation levels |
| `tests/test_compliance.py` | BASR-01..10 on flawed vs corrected drafts (flawed fails ≥5; corrected 10/10) |
| `tests/test_integrity.py` | bibliography parsing, DOI, duplicates, uncited/missing refs |
| `tests/test_basr.py` | decision types, no auto-approval, DEMO notification honesty, WhatsApp signature |

Two defects were found and fixed during this build (not hidden):
1. BASR-06 year regex captured only the century group — newest-reference
   check returned year 0. Fixed to a non-capturing group.
2. `user_roles.granted_at` had no server default, so the raw-SQL seed
   failed; also `email-validator` was missing for Pydantic `EmailStr`.
   Both fixed; seed + app boot re-verified.

## API

Full summary: `docs/openapi.yaml`. Live spec: `GET /openapi.json`,
Swagger UI at `/docs`. Base path `/api/v1`:
`/auth`, `/research-cases`, `/workflows`, `/basr`, `/compliance`,
`/integrity`, `/examiners`, `/viva`, `/notifications`, `/analytics`,
`/admin`, `/audit`, plus `GET /health`.

## Environment configuration

See `docs/.env.example` (copy to `.env`, never commit). Key variables:
`DATABASE_URL`, `JWT_SECRET_KEY`, `NOTIFICATION_MODE=demo|live`,
`WHATSAPP_*`, `EMAIL_PROVIDER`/`RESEND_API_KEY`, `TURNITIN_*`.

## Deployment

See `docs/DEPLOYMENT.md` (local, Docker, production checklist).
Security posture and open items: `docs/SECURITY_CHECKLIST.md`.

---

## Implementation report (11 Dec 2026)

### Complete
- FastAPI app boots; `/health` 200; 27 OpenAPI paths; unauthenticated
  access returns 401 (verified with TestClient).
- 50-table normalized schema (all tables from the spec, incl. `tenants`,
  `roles`/`permissions`/`user_roles`, workflow, BASR, compliance,
  integrity, examiners, viva, corrections, degree processing,
  notifications, tickets, audit, system/integration settings).
- JWT + bcrypt auth, 12-role RBAC, tenant isolation + row-level case access.
- 28-stage configurable workflow engine with transition validation,
  deadline / overdue / escalation calculation.
- BASR compliance engine: 10 rules from GU-BASR/109/26 (configurable,
  versioned, source-referenced) + structural checks via document metadata.
- Integrity engine: bibliography parsing, DOI extraction, duplicate /
  uncited / missing-reference detection, self-citation heuristic.
- Notification engine: in-app (real), email/WhatsApp adapters with honest
  DEMO simulation, WhatsApp signature verification, consent/verified-number
  refusal.
- BASR module (queue, meetings, decisions with audit rows), examiner
  nomination, viva scheduling, analytics (from stored records only),
  admin (user creation, roles, integrations), audit log read endpoint.
- DEMO seed (verified counts above) and 47 passing tests.

### Partial
- **Document management:** models + versioning exist; the upload endpoint
  (MIME allow-list, size limit, signed-URL download, malware-scan adapter)
  is **not yet built** — do not accept thesis uploads until it is.
- **Progress tracker / supervision meetings:** models exist; no dedicated
  router yet (covered by `cases`/`workflows` reads for now).
- **Support tickets:** model exists; no router yet.
- **Notifications:** in-app only is real; email/WhatsApp/SMS live paths are
  queued stubs awaiting credentials + provider verification.
- **DOI verification:** DOI is extracted and flagged *unverified*; no live
  Crossref lookup yet (adapter interface is the `doi_verified` fields).
- **Frontend:** architecture note + typed `api-client.ts` only; the Next.js
  app is a separate build (see `frontend/ARCHITECTURE.md`).

### Not implemented / stubbed (by design, honestly labelled)
- Turnitin / any similarity provider integration — no credentials, no claim.
- WhatsApp Cloud API live send — stubbed; DEMO mode simulates.
- Email live send — stubbed; DEMO mode simulates.
- Rate limiting, RLS policies, MFA, refresh-token rotation, Sentry —
  listed as TODOs in `docs/SECURITY_CHECKLIST.md`.

### Security limitations
- App-level tenant isolation is enforced and tested; Postgres RLS is not
  yet added (defence-in-depth TODO).
- No rate limiting yet — deploy behind a proxy with rate limits.
- No MFA; JWT secret must be managed via a secret manager in production.
- Audit logging covers BASR decisions; workflow transitions and document
  downloads are not yet audit-logged.

### Deployment readiness
- **Demo / pilot-ready** (seeded demo tenant, verified locally).
- **Not production-ready** until: document upload endpoint + MIME/size/
  malware checks, rate limiting, RLS, HTTPS/TLS + HSTS, secret-manager
  JWT key, and a live E2E unauthorized-access test against a running
  instance (unit tests pass; live E2E not yet run).

### Exact next actions
1. Build the document upload/download endpoints (signed URLs, MIME + size
   validation, malware-scan adapter) and their tests.
2. Add rate limiting + RLS + audit logging for transitions/downloads.
3. Scaffold the Next.js frontend per `frontend/ARCHITECTURE.md` and wire
   it to `api-client.ts`.
4. Configure WhatsApp/email credentials in a staging tenant and verify
   delivery end-to-end before flipping `NOTIFICATION_MODE=live`.
5. Run a live (non-unit) security pass: cross-tenant probes, expired-token
   probes, oversized/invalid uploads.
6. Present the demo to Director BASR / ORIC with the demo accounts above;
   collect the real workflow-stage / SLA configuration before any pilot
   with real student data (never seed demo data into a production tenant).
