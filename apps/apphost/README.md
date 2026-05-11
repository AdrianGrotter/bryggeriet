# Bryggeriet.AppHost

.NET Aspire 13 AppHost that orchestrates the Bryggeriet stack for **local development only**.

Production deploys to Vercel — this project is never shipped, deployed, or run in CI.
Its sole job is to give you a one-command path from a fresh clone to a running stack.

## What it runs

- **postgres** — Postgres 16 in a container, host port `5432`, db `bryggeriet`, user `postgres`, password `bryggeriet`
- **api** — FastAPI via `uv run uvicorn` on port `8000`, launched from `../api` using `AddUvicornApp(...).WithUv()`
- **web** — Next.js dev server on port `3000`, launched from `../web` using `AddNextJsApp(...)`
- **pgAdmin** — Aspire's optional Postgres UI (toggle on the resource if you want it)

The AppHost references sibling apps by relative path. It does not contain or duplicate
their source.

## Prerequisites

- **.NET SDK 10** (Aspire 13 targets `net10.0`)
- **Docker** (or any OCI runtime — Aspire uses it for the Postgres container)
- **uv** on `PATH` (the API service is launched as `uv run uvicorn ...`)
- **Node.js 22 + npm** (the web service is launched via `AddNextJsApp`)

All of the above are provided by the repo-root Nix dev shell (`flake.nix`).

## Run

```sh
# Preferred — uses the Aspire 13 CLI (provided by the Nix dev shell):
aspire run --project apps/apphost

# Equivalent — using dotnet directly:
cd apps/apphost && dotnet run
```

The `aspire` CLI also exposes `aspire publish`, `aspire new`, and per-resource controls
from the terminal; see `aspire --help` for the full surface.

The Aspire dashboard opens at `https://bryggeriet.dev.localhost:17000` (the `*.dev.localhost`
TLD resolves to `127.0.0.1` so cookies and CORS behave the same as a real subdomain). From
the dashboard you can see every resource, tail logs, and click through to each service.

## Notes

- The postgres password is pinned via `builder.AddParameter("postgres-password", "bryggeriet", secret: true)` so the API's `BRYGGERIET_DATABASE_URL` is a stable literal. The container only listens on localhost.
- The API receives its database URL via `BRYGGERIET_DATABASE_URL` in SQLAlchemy async form (`postgresql+asyncpg://...`).
- No OTel collector is wired up; the built-in Aspire dashboard is sufficient for local visibility (see ADR 0007 for why OTel is deferred).
