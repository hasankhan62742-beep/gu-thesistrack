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

See `DEPLOY_NOTES.md` for the full deploy notes, demo-vs-real split and
honest limits (WhatsApp / Email / Turnitin NOT configured).
