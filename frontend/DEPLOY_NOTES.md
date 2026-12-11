# GU ThesisTrack — Frontend Deploy Notes

## What this is
Next.js 15 (App Router) + TypeScript + Tailwind CSS 3 frontend for GU ThesisTrack.
All data in the default build is fictional demo data derived exactly from
`db/migrations/0002_seed_demo.sql` (4 faculties, 27 departments, 6 programs,
25 scholars, 8 supervisors, 15 cases, 28 stages, 10 compliance rules BASR-01..10,
1 BASR meeting, 3 notifications). Demo auth only — password `demo123` for every
demo account. No real student records, no real approvals.

## Logo — authentic GU emblem (verified)
`public/gu-logo.png` is the authentic Ghazi University emblem, downloaded
unmodified from the official university site: the file
`frontend/images/uni-logo.png` as published on https://www.gudgk.edu.pk/
(retrieved 11 Dec 2026 via the Wayback Machine archive of the official site,
because gudgk.edu.pk itself returns Cloudflare 403 to direct fetches).
Verified visually: the shield emblem (open book, dome, mountains and sun,
“GHAZI UNIVERSITY” ribbon), 162×150 PNG, md5 0241c2a36651465c4401fe6b0fc6a914.
It is used unmodified in the login screen, sidebar, landing page and as the
favicon (`app/icon.png`, same file). Never redraw, recolor, crop or stretch it.
If the university supplies a newer official file, replace `public/gu-logo.png`
with it and note the source here. No placeholder is in use — the authentic
file is present.

## Design system (redesign, Dec 2026)
Tokens in `tailwind.config.js` / `app/globals.css`: Navy #10243A, Deep Navy
#0B1929, Emerald #176B50 / #23835F, Gold #C49A45 (sparingly), Background
#F3F6F8, Text #172638 / #687789, Borders #E3E9EF. Inter via
`next/font/google` (falls back to the system font stack if the font fetch
fails at build time — the build must never fail over a font). Status is always
label + icon, never colour alone. Reduced-motion is respected
(`prefers-reduced-motion` in globals.css).

The 28-stage workflow engine is intact (`lib/seed.ts`, `lib/store.tsx`).
The 18-stage Research Journey (`lib/journey.ts`, `/journey`, case Timeline tab)
is a condensed milestone presentation of the same 28 stages — a mapping, not
a replacement.

## Run
```bash
cd frontend
npm install
npm run dev      # local dev on http://localhost:3000
npm run build    # production build (the gate — must pass cleanly)
npm start        # serve the production build
```

## Environment variables
| Variable | Required | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | No | Base URL of the FastAPI backend, e.g. `https://api.example.com/api/v1`. **If unset, the app runs in demo mode on local fictional data and says so in the UI** (“Demo mode — local data”). No backend URL is invented anywhere in the code. |

No other secrets exist in this frontend. Never hard-code API keys, tokens or
credentials — integration credentials belong in the backend / deployment env.

## Demo vs real
- **Demo (default):** client-side store (`lib/store.tsx`, localStorage key
  `gu-thesistrack-v1`), demo role/tenant switchers, document metadata only
  (files are not stored), notifications are in-app or simulated and labelled
  DEMO — NOT SENT.
- **Real (when NEXT_PUBLIC_API_URL is set):** the typed client in
  `lib/api-client.ts` calls the FastAPI `/api/v1` endpoints (auth JWT,
  research-cases, workflows, compliance, integrity, basr, examiners, viva,
  notifications, analytics, audit, admin). The top bar then shows
  “Live backend connected”. Demo auth must still be replaced by real accounts
  before any real user access.

## Honest limits (also shown in-app)
- WhatsApp / Email / Turnitin / DOI-Crossref: **NOT CONFIGURED**. Similarity
  percentages come only from uploaded reports, never from a Turnitin run.
  DOIs are reported unverified.
- Compliance score: informational only, human verification required.
- Document uploads: metadata only in demo mode (no private object storage).
- No rate limiting, no Postgres RLS, no MFA yet (backend gaps — see /docs
  Security checklist).

## Deploy (Vercel — handled by the deployment agent)
1. Deploy the FastAPI backend and note its public URL.
2. In the Vercel project, set `NEXT_PUBLIC_API_URL=<backend-url>/api/v1`.
3. Push this repo to GitHub and deploy to Vercel.
4. Verify the app shows “Live backend connected” and login goes through the
   backend JWT flow before giving anyone access.

## Structure
- `app/` — 33 pages (landing, login, dashboard, cases, journey, students,
  departments, proposals, policy, documents, submissions,
  progress, supervisor, basr (+ queue, meetings, decisions), oric, examiner, viva, compliance, integrity,
  notifications, tickets, reports, admin, audit, docs, qa, privacy, terms, contact)
- `components/` — `Shell.tsx` (sidebar + topbar + role/tenant switchers),
  `ui.tsx` (shared primitives)
- `lib/` — `seed.ts` (from SQL seed), `store.tsx` (context + localStorage),
  `compliance.ts` + `integrity.ts` (mirrors of the backend engines),
  `api-client.ts` (typed /api/v1 contract)
- No Google Fonts or any network fetch at build time (system font stack).
