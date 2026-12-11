# Frontend — Architecture Note (not a full build)

The production frontend is a **Next.js 14+ (App Router) + React + TypeScript +
Tailwind CSS** app. It is intentionally **not** built in this repo: the live
demo is a separate static artifact, and this repo delivers the backend,
database, services, tests and docs.

## Planned structure

```
frontend/                      # (to be scaffolded with `npx create-next-app`)
  app/
    (public)/                  # landing, login, forgot-password, privacy, terms, contact
    (app)/                     # authenticated shell: sidebar + role-aware nav
      dashboard/               # role-specific dashboards
      my-research/             # student journey + timeline
      cases/[id]/              # case detail, documents, comments
      supervisor/ basr/ oric/ examiner/ viva/ compliance/ integrity/
      notifications/ tickets/ reports/ admin/ audit/
  components/                  # design-system primitives (tokens, buttons, tables,
                               # badges, dialogs, toasts, skeletons, empty states)
  lib/api-client.ts            # -> api-client.ts in this folder (typed contract)
```

## Design system

- Premium Academic Enterprise + FinTech SaaS: dark navy `#0C2340`-family
  foundation, soft off-white surfaces, deep blue / indigo / restrained violet
  accents, gold `#B8860B` used sparingly (matches GU tenant branding).
- Typography: IBM Plex Sans (UI) / IBM Plex Serif (headings) — as in the demo.
- Lucide icons only; charts via Recharts; tables paginated, sortable, filterable.
- Route protection: middleware checks the JWT + role; **all** authorization is
  re-checked server-side — frontend role checks are cosmetic only.

## State & data

- `api-client.ts` (in this folder) is the typed contract for `/api/v1`.
- Server state via TanStack Query; auth token in `sessionStorage` (never
  localStorage for a shared-machine university context), sent as
  `Authorization: Bearer <JWT>`.
- Uploads: direct-to-private-bucket via short-lived signed URLs issued by
  the backend; never a public URL, never a secret in frontend code.

## i18n

- Clear English labels first; all strings in a `messages/en.json` catalogue
  structured for future Urdu (`ur`) localisation.
