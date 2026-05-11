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
direnv allow                  # one-time, loads the Nix flake
cd apps/apphost && dotnet run # boots api, web, and Postgres together
```

Aspire prints a dashboard URL on startup — `https://bryggeriet.dev.localhost:17000`. From there:

- **API** — http://localhost:8000 (FastAPI, OpenAPI at `/docs`)
- **Web** — http://localhost:3000 (Next.js)
- **Postgres** — exposed on the port Aspire picks; see the dashboard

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

The Python runtime on Vercel currently caps at **python3.12**, so production runs the API on 3.12 even though local development uses 3.13. Bump `apps/api/vercel.json` to `python3.13` once Vercel ships support.

### Environment variables (both projects unless noted)

- `BRYGGERIET_DATABASE_URL` — Vercel Postgres connection string. Use the pooled URL for the API.
- `BRYGGERIET_WEB_ORIGIN` — public web origin (CORS allow-list on the API).
- `API_INTERNAL_URL` — full URL of the api Vercel project, e.g. `https://bryggeriet-api.vercel.app`. Set on the web project.

### After creating the api project

Update the `destination` in `apps/web/vercel.json` to the real api project URL (the committed value is a placeholder). The web project rewrites `/api/*` to that URL so the browser never crosses origins.

### Database

[Vercel Postgres](https://vercel.com/docs/storage/vercel-postgres) — provisioned per environment, connection strings injected as env vars.

## Docs

- [`docs/adr/`](docs/adr) — Architecture Decision Records. ADRs explain **why** a choice was made.
- [`docs/design/`](docs/design) — Design specs. Specs explain **how** a feature works.

## Conventions

- [Conventional Commits](https://www.conventionalcommits.org/) — `feat:`, `fix:`, `chore:`, etc.
- Commit straight to `main`. No PR workflow — this is a single-developer project with occasional friend contributions.
- One change per commit; keep the history readable.

## Observability

Intentionally deferred. The Vercel log dashboard covers what we need for now; structured logging, traces, and metrics come later when we have users complaining. See [ADR 0007](docs/adr/0007-defer-observability.md) for the reasoning.
