# Bryggeriet

Bryggeriet — manage homebrews and the friends who make them.

## Stack

Python 3.13 / FastAPI · Next.js · PostgreSQL · .NET Aspire 13 (local) · Nix · Vercel

## Local development

### Prerequisites

- [`nix-direnv`](https://github.com/nix-community/nix-direnv) — loads the toolchain from `flake.nix` on `cd`.
- Docker (or Podman) — Aspire spins up the Postgres container.
- .NET SDK 10 — Aspire 13 targets `net10.0`. (`pkgs.dotnet-sdk_10` is provided by the Nix flake.)

### Steps

```sh
direnv allow                          # one-time, loads the Nix flake
aspire run --project apps/apphost     # boots api, web, and Postgres together
# (or `cd apps/apphost && dotnet run` — same effect)
```

Aspire prints a dashboard URL on startup — `https://bryggeriet.dev.localhost:17000`. From there:

- **API** — http://localhost:8000 (FastAPI, OpenAPI at `/docs`)
- **Web** — http://localhost:3000 (Next.js)
- **Postgres** — exposed on the port Aspire picks; see the dashboard

### Seed accounts

A `seed` Aspire resource loads fixtures on first run (idempotent on subsequent runs). Log in with either:

- `adrian@bryggeriet.local` / `bryggeriet`
- `sven@bryggeriet.local` / `bryggeriet`

You'll see a House IPA recipe, a Belgian Saison recipe, and a fermenting brew with a few log events. To start over from an empty database, `docker volume rm` the bryggeriet volume and re-run `aspire run` — the seed will repopulate.

## Repo layout

```
bryggeriet/
├── apps/
│   ├── api/          # FastAPI app + Vercel serverless entrypoint
│   ├── web/          # Next.js frontend
│   └── apphost/      # .NET Aspire orchestrator (local only)
├── bruno/            # Bruno API test collection
├── docs/
│   ├── adr/          # Architecture Decision Records
│   └── design/       # Design specs
├── flake.nix         # Nix dev shell
└── vercel.json       # Root deploy config (delegates to per-app projects)
```

## Deployment

Bryggeriet ships as **two Vercel projects** sharing this repo:

| Project           | Root directory | Framework | Notes                         |
| ----------------- | -------------- | --------- | ----------------------------- |
| `bryggeriet-web`  | `apps/web`     | Next.js   | Primary domain                |
| `bryggeriet-api`  | `apps/api`     | Other     | Python serverless functions   |

The Python runtime is pinned to **python3.13** in `apps/api/vercel.json`, matching the local dev shell. The api package uses a flat layout (`apps/api/bryggeriet_api/`) so the function entrypoint at `apps/api/api/index.py` can `from bryggeriet_api.main import app` without an install step. Dependencies for Vercel come from `apps/api/requirements.txt` (kept in lockstep with `pyproject.toml`'s `[project.dependencies]`).

### First-time deployment runbook

1. **Provision Vercel Postgres** in your Vercel team. Note both connection strings: `POSTGRES_URL` (pooled, for app traffic) and `POSTGRES_URL_NON_POOLING` (direct, for migrations).
2. **Create `bryggeriet-api` Vercel project**: Root Directory `apps/api`, Framework "Other". Set env vars:
   - `BRYGGERIET_DATABASE_URL` = the pooled `POSTGRES_URL` rewritten to `postgresql+asyncpg://...` form
   - `BRYGGERIET_WEB_ORIGIN` = the web project's eventual URL
   - `BRYGGERIET_ENVIRONMENT` = `production`
3. **Run the initial migration locally against prod**, using the non-pooled URL:
   ```sh
   BRYGGERIET_DATABASE_URL='postgresql+asyncpg://...non-pooling...' uv run --extra dev alembic upgrade head
   ```
4. **Deploy the api project**. The URL Vercel assigns becomes the upstream for step 5.
5. **Edit `apps/web/vercel.json`**: replace the placeholder `bryggeriet-api.vercel.app` in the `/api/:path*` rewrite destination with the real api project URL from step 4. Commit and push.
6. **Create `bryggeriet-web` Vercel project**: Root Directory `apps/web`, Framework "Next.js". Set env vars:
   - `API_INTERNAL_URL` = the api project URL from step 4
   - `NEXT_PUBLIC_APP_NAME` = `Bryggeriet`
7. **Deploy the web project**. Smoke-test login at the web URL.

For migrations after the first deploy: re-run step 3 with the new revision before pushing the feature commit. Automating this is a Future Direction in [ADR 0005](docs/adr/0005-deployment-topology.md).

## Docs

- [`docs/adr/`](docs/adr) — Architecture Decision Records. ADRs explain **why** a choice was made.
- [`docs/design/`](docs/design) — Design specs. Specs explain **how** a feature works.

## Conventions

- [Conventional Commits](https://www.conventionalcommits.org/) — `feat:`, `fix:`, `chore:`, etc.
- Commit straight to `main`. No PR workflow — this is a single-developer project with occasional friend contributions.
- One change per commit; keep the history readable.

## Observability

Intentionally deferred. The Vercel log dashboard covers what we need for now; structured logging, traces, and metrics come later when we have users complaining. See [ADR 0007](docs/adr/0007-defer-observability.md) for the reasoning.
