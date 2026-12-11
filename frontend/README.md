# GU ThesisTrack — Frontend

**GU ThesisTrack — Research Lifecycle & Thesis Governance**

**Prototype — Proposed for Ghazi University.** This is a demonstration
prototype. It is not an official system of Ghazi University and does not
imply university endorsement or affiliation.

Next.js 15 (App Router) + TypeScript + Tailwind CSS 3. All data in the
default build is fictional demo data derived exactly from
`db/migrations/0002_seed_demo.sql`. Demo auth only — password `demo123`.

## Logo
`public/gu-logo.png` is the authentic Ghazi University emblem, downloaded
unmodified from the official site https://www.gudgk.edu.pk/
(`frontend/images/uni-logo.png`, retrieved via the Wayback Machine archive of
the official site because the live site returns Cloudflare 403 to direct
fetches). Verified visually on 11 Dec 2026. Never redraw, recolor, crop or
stretch it. If the university supplies a newer official file, replace it and
note the source in `DEPLOY_NOTES.md`. No placeholder is in use.

## Run
```bash
npm install
npm run dev
npm run build
```

## Env
`NEXT_PUBLIC_API_URL` — FastAPI backend base URL (e.g. `https://api.example.com/api/v1`).
Unset = demo mode on local fictional data (labelled in the UI).

## Live mode vs demo mode (real-API wiring)

**Live mode** — when `NEXT_PUBLIC_API_URL` is set (Vercel: Production scope,
then redeploy):

- **Auth is real JWT.** The login page calls `POST {NEXT_PUBLIC_API_URL}/api/v1/auth/login`
  with email + password and stores the JWT in `sessionStorage` (key `tt_token`;
  this is the pattern the API client already used — it is NOT an httpOnly
  cookie, so a successful XSS could read it; moving the token to an httpOnly
  cookie is a known hardening step). Role and tenant come from the token plus
  `GET /api/v1/auth/me`. **There is no MFA yet.** The demo password `demo123`
  is NOT a login path in live mode, and the demo account list is hidden.
  Login is rate-limited server-side (5 attempts/minute per IP → 429).
- **Data comes from the API.** After login the store fetches cases,
  notifications, progress reports, supervision meetings, support tickets,
  documents and the BASR queue from `/api/v1` and renders them. **Production
  starts empty**: an empty database shows honest empty states (zeros, "No
  cases yet"), never fabricated numbers.
- **Document upload is real.** `POST /api/v1/documents/upload` — PDF/DOCX
  only, 25 MB max, content-verified server-side (magic bytes, not the
  extension). Files go to a private Supabase Storage bucket; downloads are
  short-lived signed URLs only. When storage is not configured the API
  answers 503 and no document record is created.
- **Known live-mode limits (honest, not yet wired):** BASR decisions,
  stage transitions, viva scheduling, submissions review, examiner
  evaluations and comments are still local/demo-only actions in the UI and
  are blocked with an explicit message in live mode — they do not touch the
  API. The displayed workflow stage for a live case is derived from its
  progress percent (the API does not yet return a stage id per case); the
  BASR queue itself comes from the real `GET /basr/queue` endpoint.
  WhatsApp / Email / Turnitin remain demo adapters on the backend.
  The supervisor directory and scholar details (names, registration numbers)
  are not yet exposed by the API — live cases show the scholar id only.

**Demo mode** — when `NEXT_PUBLIC_API_URL` is unset:

- The workspace starts **empty**. Fictional demo data (15 GU cases, 25
  scholars, 8 supervisors) loads ONLY when the user explicitly clicks
  **"Load demo data"** (dashboard) — it never loads automatically. Demo auth
  is the 12 demo accounts with password `demo123`; role/tenant switchers
  work; everything is stored in `localStorage` under `gu-thesistrack-v1`.
  "Reset demo data" empties the workspace again.

See `DEPLOY_NOTES.md` for the full deploy notes, demo-vs-real split and
honest limits (WhatsApp / Email / Turnitin NOT configured).
