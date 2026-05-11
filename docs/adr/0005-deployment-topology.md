# 0005: Deployment Topology (Vercel-only)

**Status:** Proposed

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

**Related ADRs:**
- [0001: System Architecture Overview](0001-system-architecture-overview.md)
- [0003: Authentication & Sessions](0003-authentication-sessions.md)
- [0006: Dependency Management](0006-dependency-management.md)
- [0007: Defer Observability](0007-defer-observability.md)

---

## Context

Bryggeriet has to be reachable on the internet for a small group of friends, cheaply, with effectively zero sysadmin burden. The friend-group operational model means whoever holds the keys is also whoever is on call; there is no rotation. That puts a hard ceiling on how many providers, dashboards, and bills we are willing to absorb.

An earlier sketch had three providers: Fly.io for the Python API, Vercel for the Next.js web, and Neon for Postgres. Three providers means three sets of credentials, three billing surfaces, three status pages to check during an outage, and three places where a free tier can quietly tighten. For a CRUD app that, on a busy day, sees a dozen requests, that is the wrong shape. We want one provider, one bill, one auth context. The trade we are accepting is whatever Vercel-specific quirks come with running a Python API on a serverless runtime — we record those quirks here so they are not a surprise in six months.

The forcing function is a deployment that a single contributor can stand up, debug, and hand off without writing a runbook. Vercel's Git-driven deploys, its built-in Postgres, and its log dashboard cover all three.

---

## Decision

We deploy as **two Vercel projects plus one Vercel Postgres instance**, all in the same Vercel team.

### Project layout

1. **`bryggeriet-web`** — Vercel project with **Root Directory** `apps/web`, framework preset **Next.js**. Standard Next.js build; no special configuration beyond the rewrite below.
2. **`bryggeriet-api`** — Vercel project with **Root Directory** `apps/api`, framework preset **Other**. Vercel uses the Python runtime declared in `apps/api/vercel.json` rather than auto-detecting.
3. **Vercel Postgres** — provisioned in the same team. Vercel exposes the connection strings as environment variables on the api project (`POSTGRES_URL`, `POSTGRES_URL_NON_POOLING`, etc.). The api maps `POSTGRES_URL` → `BRYGGERIET_DATABASE_URL` at build/runtime, rewritten into the SQLAlchemy async shape (`postgresql+asyncpg://...`).

### Routing

`apps/web/vercel.json` rewrites `/api/:path*` to `https://bryggeriet-api.vercel.app/api/:path*` (or whatever the api project's production URL becomes on first deploy). From the browser's perspective the api is same-origin with the web — cookies set on the web origin reach the api without `SameSite=None`, and there is no CORS preflight on routine requests.

### Python serverless entrypoint

The `apps/api/` directory uses a **flat package layout** (`apps/api/bryggeriet_api/`, not `apps/api/src/bryggeriet_api/`) so the application package is importable from the function's working directory without an install step. Vercel's Python builder installs deps from `apps/api/requirements.txt` (which mirrors `[project.dependencies]` in `pyproject.toml`). Local development uses `uv sync` against the same `pyproject.toml`.

`apps/api/vercel.json`:

```json
{
  "functions": {
    "api/index.py": {
      "runtime": "python3.13"
    }
  },
  "rewrites": [
    { "source": "/(.*)", "destination": "/api/index.py" }
  ]
}
```

Every request the api project receives lands on `apps/api/api/index.py`, which re-exports `app` from `bryggeriet_api.main`. The runtime is pinned to `python3.13`, matching the local dev shell. Vercel added 3.13 support in February 2026; 3.14 is also available if/when we choose to move forward again.

### Root no-op

`vercel.json` at the repo root:

```json
{
  "ignoreCommand": "echo 'Root project ignored — use apps/web and apps/api Vercel projects'"
}
```

Prevents accidental root-project deployments if someone imports the repo without setting a Root Directory.

### Environment variables

**`bryggeriet-api`:**

- `BRYGGERIET_DATABASE_URL` — derived from `POSTGRES_URL` at runtime (asyncpg-shaped).
- `BRYGGERIET_WEB_ORIGIN` — the web project's production URL. Used for CORS *only* if cross-site requests ever happen; same-origin via rewrite means this is a defensive default.
- `BRYGGERIET_ENVIRONMENT` — `preview` for preview deploys, `production` for prod.

**`bryggeriet-web`:**

- `API_INTERNAL_URL` — the api project's URL, used for server-side fetches from RSCs.
- `NEXT_PUBLIC_APP_NAME` — display name surfaced in the UI.

### Branch deploys

Every push to `main` deploys to production on both projects. Pushes to non-main branches trigger preview deploys on both projects (rarely used — see [ADR 0001](0001-system-architecture-overview.md)'s note on the absence of a PR workflow).

### Migrations

Alembic runs are **manual** for v1. The api uses the pooled `POSTGRES_URL` for app traffic and the non-pooled `POSTGRES_URL_NON_POOLING` for migrations, because Vercel Postgres's transaction-mode pooler breaks DDL. The operator runs `uv run alembic upgrade head` from local, with `BRYGGERIET_DATABASE_URL` pointing at the prod non-pooling URL, when shipping a schema change. Automating this is a Future Direction.

---

## Rationale

### Why all-on-Vercel?

One provider, one bill, one auth context. Vercel Postgres is Neon under the hood with a managed connection pooler, so we get Neon's PgBouncer and branching capabilities without managing the Neon account separately. The cost of avoiding three-provider sprawl is real lock-in to Vercel for the API runtime; we accept that for the friend-group operational simplicity it buys.

### Why two Vercel projects, not one?

Vercel's monorepo support is `Root Directory`-driven, and one project per Root Directory is the supported shape. Two projects means web and api have independent build caches, independent lockfiles, and independent rebuild cadences — a Python dep bump does not invalidate the Next.js build cache, and vice versa. The cost is that the rewrite destination URL has to be kept in sync with the api project's production URL; that is a one-time fact at first deploy.

### Why Python serverless instead of a long-running container?

Cold starts of 1–3s on rarely-hit endpoints are acceptable for our traffic profile. The trade-off is no in-process state — sessions live in the database ([ADR 0003](0003-authentication-sessions.md)), and there is no in-memory cache, no background worker, and no websocket. The 10s hobby-tier execution limit is well within CRUD response times. If either constraint stops holding, we move the api to Fly.io and the rest of the stack is unchanged.

### Why a flat package layout and a separate `requirements.txt`?

Vercel's Python build pipeline reads deps from `requirements.txt`, `pyproject.toml`, or `Pipfile`. The `pyproject.toml` path goes through `uv` and requires a `uv.lock` for reliable installs — without the lock, the builder may skip dep installation entirely (a known regression). Keeping a mirror `requirements.txt` is the path of least friction: Vercel reads it predictably, and we keep `pyproject.toml` as the local-dev source of truth.

The flat package layout (no `src/` directory) means `bryggeriet_api/` sits next to `api/index.py`, so the package is importable from the function's working directory without `pip install -e .`. The `src/` layout's main benefit — preventing accidental imports of the source tree over an installed version — does not apply to a single-project FastAPI app running on a serverless function.

### Why match the Vercel Python runtime exactly to the dev shell?

Vercel added Python 3.13 support in February 2026, so the dev shell (`pkgs.python313`) and the deployed runtime (`apps/api/vercel.json` → `python3.13`) line up. If we ever want to ride the bleeding edge, Vercel also supports `python3.14` — a one-line flip in `apps/api/vercel.json`. Matching versions across dev and prod means no "works on 3.13 but fails on 3.12" surprises at deploy time.

### Why manual Alembic migrations for v1?

Migrations against prod warrant a human in the loop while there is exactly one contributor. Automating migrations gets revisited when we have more than one person regularly merging schema changes — at that point the foot-gun of "merged a feature, forgot to migrate" gets large enough to justify the deploy-step complexity.

---

## Consequences

### Positive

1. **Single provider, single bill**: one billing surface, one credential set, one status page.
2. **Free tier covers expected traffic**: a friend group's request volume sits well inside Vercel's hobby tier and Vercel Postgres's free row/connection budget.
3. **Preview URLs per branch with no setup**: every non-main push gets a working preview environment on both projects, without configuring CI.
4. **Same-origin cookies via the rewrite**: the web → api rewrite means the session cookie set on the web origin reaches the api without `SameSite=None` or CORS preflights.

### Negative

1. **Cold starts**: rarely-hit api endpoints take 1–3s on first request after the runtime has scaled to zero. Felt most on the login page after a long idle.
2. **10s execution limit**: hobby-tier serverless functions hard-cap at 10s. Long-running work (e.g. CSV exports of a large brew history) is not possible without offloading — not planned for v1.
3. **Vendor lock-in for the api runtime**: moving off Vercel means repackaging the Python function as a long-running container. FastAPI itself is unchanged, but the entrypoint, the cold-start assumptions, and the connection-pooling story all shift.
4. **Manual migrations are an operator burden**: forgetting to run `alembic upgrade head` before a feature merge will break prod silently until the first request hits the new schema. The mitigation is process discipline, which is fragile.

### Neutral

1. **Two Vercel projects means the rewrite URL is a deployment-time fact**: the placeholder `https://bryggeriet-api.vercel.app` in `apps/web/vercel.json` is replaced with the actual api project URL on first deploy. Documented but easy to miss.
2. **Vercel Postgres is Neon-branded-as-Vercel**: we inherit Neon's PgBouncer pooling and branching for free, even though we do not use branching yet. If we ever want it, it is already there.
3. **Two runtime URLs at the same surface area**: same-origin from the browser via rewrite, two different origins from server-side code. Server-side fetches use `API_INTERNAL_URL`; client-side fetches use `/api/...`. Two paths, one mental model.

---

## Future Directions

1. **Automate migrations via a deploy step.** A GitHub Action (or Vercel deploy hook) that runs `uv run alembic upgrade head` against the non-pooling URL after a successful api deploy. Removes the "forgot to migrate" foot-gun.
2. **Move the api to Fly.io if cold starts or the 10s limit become painful.** The rest of the stack stays put; only the api's deploy pipeline and entrypoint change.
3. **Staging environment using Vercel preview deploys against a branch DB.** Neon's branching (already available under Vercel Postgres) gives a cheap path to a per-branch database, isolating preview deploys from prod data.
