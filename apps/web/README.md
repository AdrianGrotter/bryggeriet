# @bryggeriet/web

Next.js 16 + React 19 frontend for **Bryggeriet** — a friends-only brewing management app.

## Prerequisites

- Node 22 LTS
- npm

## Local development

```bash
npm install
npm run dev
```

The app runs on <http://localhost:3000>.

### Backend proxy

In dev, `next.config.ts` rewrites `/api/*` to `http://localhost:8000/api/*`, so
the FastAPI backend in `apps/api/` is reachable through the Next.js dev server
without CORS pain. Start the API separately on port 8000.

In production, Vercel routes `/api/*` to the FastAPI serverless function via
`vercel.json` at the repo root — the same frontend code works without changes.

## Scripts

| script              | purpose                                |
| ------------------- | -------------------------------------- |
| `npm run dev`       | Next dev server on port 3000           |
| `npm run build`     | Production build                       |
| `npm run start`     | Run the production build               |
| `npm run lint`      | ESLint (Next core-web-vitals + TS)     |
| `npm run typecheck` | `tsc --noEmit`                         |
| `npm run format`    | Prettier (with Tailwind class sorting) |

## Environment

Copy `.env.example` to `.env.local` and adjust as needed.

- `API_INTERNAL_URL` — server-side base URL for the FastAPI backend (used for
  server-side fetches in RSCs). Defaults to `http://localhost:8000`.
- `NEXT_PUBLIC_APP_NAME` — display name, exposed to the browser.
