# 0004: Local Development Orchestration - Design Specification

**Related ADR:** [0004: Local Development Orchestration (Aspire)](../adr/0004-local-development-orchestration.md)

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

---

## Overview

This spec describes the concrete shape of the .NET Aspire AppHost at `apps/apphost/` that orchestrates Bryggeriet's local stack: a Postgres 16 container (with pgAdmin sidecar), a FastAPI uvicorn process, and a Next.js dev server. It enumerates each service's command, working directory, port, and environment-variable wiring; sketches the startup sequence; and calls out the operational details (dashboard URL, data persistence, hot-reload behaviour, in-source `TODO` items) that future contributors need.

The AppHost is **local-only**. Production runs on Vercel — see [0005: Deployment Topology](0005-deployment-topology.md). Toolchain provisioning (`dotnet`, `uv`, `node`) comes from the Nix dev shell — see [0006: Dependency Management](../adr/0006-dependency-management.md). The architectural framing of the three-app monorepo is in [0001: System Architecture Overview](0001-system-architecture-overview.md).

### Related Documents

- [0001: System Architecture Overview - Design Specification](0001-system-architecture-overview.md)
- [0006: Dependency Management](../adr/0006-dependency-management.md)
- [0007: Defer Observability](../adr/0007-defer-observability.md)

---

## Service Graph

```mermaid
graph TB
    AppHost["Bryggeriet.AppHost<br/>(dotnet run)"]
    Postgres["postgres<br/>(Postgres 16 + pgAdmin)<br/>localhost:5432"]
    API["api<br/>(uv run uvicorn)<br/>localhost:8000"]
    Web["web<br/>(npm run dev)<br/>localhost:3000"]
    Dashboard["Aspire Dashboard<br/>https://localhost:17000"]

    AppHost -->|spawns| Postgres
    AppHost -->|spawns| API
    AppHost -->|spawns| Web
    AppHost -->|hosts| Dashboard

    Postgres -.->|BRYGGERIET_DATABASE_URL<br/>postgresql+asyncpg://...| API
    API -.->|API_INTERNAL_URL<br/>http://localhost:8000| Web
```

Solid arrows are process supervision relationships; dotted arrows are environment-variable injections established at AppHost build time.

---

## Service Definitions

### `postgres`

| Property | Value |
|---|---|
| Aspire resource type | `AddPostgres("postgres")` |
| Image | `postgres:16` (pinned via `WithImage("postgres", "16")`) |
| Host port | `5432` |
| Working directory | n/a (container) |
| Environment injections | `POSTGRES_USER=bryggeriet`, `POSTGRES_PASSWORD=bryggeriet`, `POSTGRES_DB=bryggeriet` (set via `WithEnvironment`) |
| Persistence | `WithDataVolume()` — named Docker volume retained across `dotnet run` invocations |
| Sidecar | `WithPgAdmin()` — pgAdmin UI surfaced via the Aspire dashboard |
| Logical database | `postgres.AddDatabase("bryggeriet")` → injected as `ConnectionStrings__bryggeriet` on referencing services |

Credentials are intentionally trivial and committed to `Program.cs`; this container is bound to localhost and the values are never used anywhere real.

### `api`

| Property | Value |
|---|---|
| Aspire resource type | `AddExecutable(...)` |
| Command | `uv run uvicorn bryggeriet_api.main:app --reload --port 8000` |
| Working directory | `../api` (relative to `apps/apphost/`) |
| Host port | `8000` (via `WithHttpEndpoint(port: 8000, name: "http")`) |
| Database reference | `WithReference(db)` — Aspire injects `ConnectionStrings__bryggeriet` (ADO-style) |
| Explicit env injection | `BRYGGERIET_DATABASE_URL=postgresql+asyncpg://bryggeriet:bryggeriet@localhost:5432/bryggeriet` |
| Hot reload | uvicorn `--reload` watches `apps/api/` and restarts on save |

The API does not currently consume the Aspire-injected `ConnectionStrings__bryggeriet`; it reads `BRYGGERIET_DATABASE_URL` only. See *Connection string bridging* under Implementation Considerations.

### `web`

| Property | Value |
|---|---|
| Aspire resource type | `AddNpmApp(name: "web", workingDirectory: "../web", scriptName: "dev")` |
| Command | `npm run dev` (resolves to `next dev`) |
| Working directory | `../web` (relative to `apps/apphost/`) |
| Host port | `3000` (via `WithHttpEndpoint(port: 3000, env: "PORT")`) |
| API reference | `WithReference(api)` |
| Explicit env injection | `API_INTERNAL_URL=<api.GetEndpoint("http")>` — typically `http://localhost:8000` |
| Hot reload | Next.js dev server watches `apps/web/` and HMRs on save |

Server-side code (RSCs, route handlers) reads `process.env.API_INTERNAL_URL` directly. Browser-side requests use the existing `/api/*` rewrite in `next.config.ts` and stay origin-relative.

---

## Startup Sequence

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant AppHost as Aspire AppHost
    participant PG as postgres
    participant PGA as pgAdmin
    participant API as api (uvicorn)
    participant Web as web (next dev)
    participant Dash as Dashboard

    Dev->>AppHost: dotnet run
    AppHost->>Dash: bind https://localhost:17000
    AppHost->>PG: docker run postgres:16 (with data volume)
    PG-->>AppHost: container healthy
    AppHost->>PGA: docker run pgadmin (sidecar)
    AppHost->>API: spawn `uv run uvicorn ... --port 8000` (cwd=../api)
    Note over API: env: BRYGGERIET_DATABASE_URL,<br/>ConnectionStrings__bryggeriet
    API-->>AppHost: HTTP listener on :8000
    AppHost->>Web: spawn `npm run dev` (cwd=../web)
    Note over Web: env: API_INTERNAL_URL=http://localhost:8000,<br/>PORT=3000
    Web-->>AppHost: HTTP listener on :3000
    AppHost-->>Dev: dashboard URL printed
    Dev->>Dash: open https://localhost:17000
```

Aspire does not currently impose a strict ordering between `api` and `web` — both start in parallel after Postgres is healthy. `web`'s server-side fetches tolerate `api` not being ready yet (Next.js dev pages requesting the API surface a normal connection-refused error in the dashboard's log pane, and a save-triggered HMR retries on the next request).

---

## Operational Notes

### Dashboard URL

`https://localhost:17000` — every resource appears as a row with status, log tail, endpoint URLs, and an environment-variables panel. The dashboard's TLS cert is the Aspire dev cert; `dotnet dev-certs https --trust` once per machine clears the browser warning.

### pgAdmin URL

pgAdmin is registered as a sidecar resource by `WithPgAdmin()` and appears in the Aspire dashboard with its own endpoint link. Open it from the dashboard rather than memorising the port; Aspire chooses the host port and may renumber across versions.

### Data persistence

The Postgres container uses `WithDataVolume()`, which creates a named Docker volume scoped to the AppHost project. Stopping the AppHost (Ctrl-C) leaves the volume intact; the next `dotnet run` mounts the same volume and the database is exactly where you left it.

### Resetting state

To start from an empty database:

```bash
docker volume ls | grep bryggeriet     # find the volume name
docker volume rm <volume-name>          # remove it
cd apps/apphost && dotnet run           # next startup recreates the volume empty
```

Once Future Direction #3 (the `seed-data` resource) lands, a fresh volume will populate with fixtures automatically.

### Hot reload

Two independent watchers run simultaneously:

- **API:** uvicorn `--reload` watches `apps/api/` and restarts the Python process on file save. Aspire is not involved.
- **Web:** Next.js's dev server HMRs `apps/web/` on save. Aspire is not involved.
- **AppHost:** editing `apps/apphost/Program.cs` restarts the corresponding Aspire resource on the next `dotnet run`. There is no `dotnet watch` story here — re-run `dotnet run` manually after editing `Program.cs`.

### `TODO` items in `Program.cs`

Four inline `TODO verify against Aspire 9.x docs` comments mark places where the Aspire 9 preview API shifted across releases and the current code is pinned to a working shape that should be reconfirmed against the released 9.x docs:

1. **Postgres `WithEnvironment` vs. `WithPassword`/`WithUserName`.** We set credentials via `WithEnvironment`. Some 9.x versions expose typed overloads that also flow into the Aspire-generated connection string — prefer those once confirmed.
2. **`AddExecutable` signature.** Confirmed in 9 preview docs as `(name, command, workingDirectory, params args)`. Reconfirm against the released 9.x reference.
3. **Async environment callback for the database URL bridge.** The current `BRYGGERIET_DATABASE_URL` is a hardcoded literal. The intended shape is an `EnvironmentCallbackContext` callback that resolves `db.Resource.ConnectionStringExpression.GetValueAsync` and rewrites the ADO pairs into a `postgresql+asyncpg://...` URL — pinned awaiting confirmed API.
4. **`WithHttpEndpoint(port, env: "PORT")` for npm apps.** Some 9.x previews renamed `env:` to `targetPort:` plus a separate `WithEnvironment("PORT", "3000")`. If `env:` ever stops compiling, swap to the two-call form.

---

## Implementation Considerations

### Connection string bridging

Aspire's `WithReference(db)` injects `ConnectionStrings__bryggeriet` as ADO.NET-style key=value pairs (`Host=localhost;Port=5432;Username=bryggeriet;Password=bryggeriet;Database=bryggeriet`). SQLAlchemy's asyncpg driver does not parse this format — it requires a URL (`postgresql+asyncpg://user:pass@host:port/db`).

The current workaround sets `BRYGGERIET_DATABASE_URL` as a literal string in `Program.cs` that mirrors the credentials passed to the Postgres container. This is correct end-to-end on localhost but duplicates the source of truth: changing the password in `WithEnvironment("POSTGRES_PASSWORD", ...)` without also updating the literal silently breaks the API.

The planned fix is a callback-based environment injection:

```csharp
.WithEnvironment(async ctx =>
{
    var cs = await db.Resource.ConnectionStringExpression
        .GetValueAsync(ctx.CancellationToken);
    ctx.EnvironmentVariables["BRYGGERIET_DATABASE_URL"] = ToAsyncpgUrl(cs);
})
```

where `ToAsyncpgUrl` parses the ADO pairs and emits the SQLAlchemy URL. The exact callback overload is one of the four flagged `TODO` items — Aspire 9 previews varied the signature, so the shape is pinned until verified.

### No OTel collector

Aspire's dashboard has built-in OTLP ingestion and traces .NET services natively. The Python and Node services here emit nothing over OTLP — we have not instrumented them, in line with the deferral in [ADR 0007](../adr/0007-defer-observability.md). The dashboard's "Console logs" pane still streams stdout/stderr from each process, which is sufficient for local debugging. Revisit if the deferral triggers in ADR 0007 fire.

### Friend-contributor onboarding

The Nix dev shell ([ADR 0006](../adr/0006-dependency-management.md)) provisions `dotnet`, `uv`, and `node` on `PATH`. The expected first-time sequence is:

```bash
direnv allow            # one-time, on first cd into the repo
cd apps/apphost
dotnet run              # full stack up, dashboard at https://localhost:17000
```

No `pip install`, no `npm install` invoked by hand, no `psql` to provision a database. `uv run` populates the API venv on first use, `npm run dev` triggers `next` to set itself up, and Aspire pulls the Postgres image on first run. Subsequent runs are immediate.

### .NET SDK as a hard dependency

The AppHost requires the .NET 9 SDK at runtime. The Nix flake handles this transparently, but contributors outside the flake (or running on a machine where `nix develop` is not active) will see a `dotnet: command not found`. The README at `apps/apphost/README.md` lists the prerequisites explicitly so the failure mode is obvious.
