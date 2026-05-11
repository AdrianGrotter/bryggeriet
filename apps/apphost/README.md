# Bryggeriet.AppHost

.NET Aspire AppHost that orchestrates the Bryggeriet stack for **local development only**.

Production deploys to Vercel — this project is never shipped, deployed, or run in CI.
Its sole job is to give you a one-command path from a fresh clone to a running stack.

## What it runs

- **postgres** — Postgres 16 in a container (port `5432`, db/user/password `bryggeriet`)
- **api** — FastAPI via `uv run uvicorn` (port `8000`), launched from `../api`
- **web** — Next.js via `npm run dev` (port `3000`), launched from `../web`
- **pgadmin** — sidecar UI for the Postgres container (opened from the Aspire dashboard)

The AppHost references sibling apps by relative path. It does not contain or duplicate
their source.

## Prerequisites

- **.NET SDK 9.0+**
- **Docker** (or any compatible runtime — Aspire uses it to run the Postgres container)
- **uv** on `PATH` (the API service is launched as `uv run ...`)
- **Node.js + npm** (the web service is launched as `npm run dev`)

## Run

```sh
cd apps/apphost
dotnet run
```

The Aspire dashboard opens at `https://localhost:17000`. From there you can see every
resource, tail logs, and click through to each service's endpoint.

## Notes

- Credentials baked into `Program.cs` are intentionally trivial — this stack is bound
  to localhost and the values are committed. Do **not** copy them anywhere real.
- The API receives its database URL via `BRYGGERIET_DATABASE_URL` in SQLAlchemy
  async form (`postgresql+asyncpg://...`). See the inline `TODO` in `Program.cs` for
  the planned upgrade to a callback-resolved Aspire connection string.
- No OTel collector is wired up; the built-in Aspire dashboard is sufficient for
  local visibility.
