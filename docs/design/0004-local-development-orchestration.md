# 0004: Local Development Orchestration - Design Specification

**Related ADR:** [0004: Local Development Orchestration (Aspire)](../adr/0004-local-development-orchestration.md)

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

---

## Overview

This spec describes the concrete shape of the .NET Aspire 13 AppHost at `apps/apphost/` that orchestrates Bryggeriet's local stack: a Postgres 16 container, a FastAPI uvicorn process (via Aspire's first-class `AddUvicornApp` + `WithUv()` integration), and a Next.js dev server (via `AddNextJsApp` + `WithBrowserLogs`). The AppHost is a single-file `AppHost.cs` with top-level statements targeting .NET 10. It enumerates each service's command, working directory, port, and environment-variable wiring; sketches the startup sequence; and calls out the operational details (dashboard URL, data persistence, hot-reload behaviour) that future contributors need.

The AppHost is **local-only**. Production runs on Vercel — see [0005: Deployment Topology](0005-deployment-topology.md). Toolchain provisioning (`dotnet`, `uv`, `node`) comes from the Nix dev shell — see [0006: Dependency Management](../adr/0006-dependency-management.md). The architectural framing of the three-app monorepo is in [0001: System Architecture Overview](0001-system-architecture-overview.md).

### Related Documents

- [0001: System Architecture Overview - Design Specification](0001-system-architecture-overview.md)
- [0006: Dependency Management](../adr/0006-dependency-management.md)
- [0007: Defer Observability](../adr/0007-defer-observability.md)

---

## Service Graph

```mermaid
graph TB
    AppHost["Bryggeriet.AppHost<br/>(aspire run · net10.0)"]
    Postgres["postgres<br/>(Postgres 16 container)<br/>localhost:5432"]
    Migrate["migrate<br/>(uv run alembic upgrade head)<br/>one-shot"]
    Seed["seed<br/>(uv run python -m bryggeriet_api.seed)<br/>one-shot, idempotent"]
    API["api<br/>(uv run uvicorn)<br/>localhost:8000"]
    Web["web<br/>(next dev)<br/>localhost:3000"]
    Dashboard["Aspire Dashboard<br/>https://bryggeriet.dev.localhost:17000"]

    AppHost -->|spawns| Postgres
    AppHost -->|spawns| Migrate
    AppHost -->|spawns| Seed
    AppHost -->|spawns| API
    AppHost -->|spawns| Web
    AppHost -->|hosts| Dashboard

    Postgres -.->|waits-healthy| Migrate
    Migrate -.->|waits-completion| Seed
    Seed -.->|waits-completion| API
    Postgres -.->|BRYGGERIET_DATABASE_URL| Migrate
    Postgres -.->|BRYGGERIET_DATABASE_URL| Seed
    Postgres -.->|BRYGGERIET_DATABASE_URL| API
    API -.->|API_INTERNAL_URL<br/>http://localhost:8000| Web
```

Solid arrows are process-supervision relationships; dotted arrows are environment-variable injections established at AppHost build time.

---

## Service Definitions

### `postgres`

| Property | Value |
|---|---|
| Aspire resource type | `AddPostgres("postgres", password: postgresPassword)` |
| Image tag | `postgres:16` (via `WithImageTag("16")`) |
| Host port | `5432` (via `WithHostPort(5432)`) |
| User | `postgres` (Aspire default) |
| Password | pinned via `builder.AddParameter("postgres-password", "bryggeriet", secret: true)` |
| Persistence | `WithDataVolume()` — named Docker volume retained across `dotnet run` invocations |
| Logical database | `postgres.AddDatabase("bryggeriet")` |

The password is pinned via a named Aspire parameter so the API can use a predictable asyncpg URL. The container only listens on localhost; the credentials are dev-only.

### `migrate`

| Property | Value |
|---|---|
| Aspire resource type | `AddExecutable("migrate", "uv", "../api", "run", "alembic", "upgrade", "head")` |
| Working directory | `../api` (relative to `apps/apphost/`) |
| Ordering | `.WaitFor(db)` — Aspire blocks `migrate` startup until the database resource is healthy |
| Explicit env injection | `BRYGGERIET_DATABASE_URL=postgresql+asyncpg://postgres:bryggeriet@localhost:5432/bryggeriet` |
| Lifetime | one-shot — exits with code 0 once `alembic upgrade head` finishes; a no-op when the database is already at head |

The api `.WaitForCompletion(migrate)`s on this resource (transitively, via `seed`), so requests never hit an unmigrated schema. Logs from each migration run surface in the Aspire dashboard's "migrate" pane.

### `seed`

| Property | Value |
|---|---|
| Aspire resource type | `AddExecutable("seed", "uv", "../api", "run", "python", "-m", "bryggeriet_api.seed")` |
| Working directory | `../api` (relative to `apps/apphost/`) |
| Ordering | `.WaitForCompletion(migrate)` — runs after schema is current |
| Explicit env injection | `BRYGGERIET_DATABASE_URL=postgresql+asyncpg://postgres:bryggeriet@localhost:5432/bryggeriet` |
| Lifetime | one-shot — exits 0 after inserting fixtures, or immediately if the marker user already exists |
| Idempotency | checks for `adrian@bryggeriet.local` and skips when present |

Inserts two users (`adrian@bryggeriet.local`, `sven@bryggeriet.local`, both with password `bryggeriet`), two recipes (House IPA owned by adrian, Belgian Saison owned by sven, both with full nested children), and one in-progress brew (`fermenting` status) on the IPA with three log events. The seed script lives at `apps/api/bryggeriet_api/seed.py`; production AppHosts never include this resource.

### `api`

| Property | Value |
|---|---|
| Aspire resource type | `AddUvicornApp("api", "../api", "bryggeriet_api.main:app")` |
| Package manager | `.WithUv()` — Aspire launches the app via `uv run uvicorn ...` |
| HTTPS cert | `.WithoutHttpsCertificate()` — the Python process is HTTP-only on localhost |
| Working directory | `../api` (relative to `apps/apphost/`) |
| Host port | `8000` (via `WithHttpEndpoint(port: 8000)`) |
| Health check | `.WithHttpHealthCheck("/healthz")` — Aspire polls and surfaces status on the dashboard |
| Ordering | `.WaitForCompletion(seed)` — Aspire blocks `api` startup until migrations have applied *and* dev fixtures have loaded (transitive via `seed → migrate`) |
| Explicit env injection | `BRYGGERIET_DATABASE_URL=postgresql+asyncpg://postgres:bryggeriet@localhost:5432/bryggeriet` |
| Hot reload | `AddUvicornApp` runs uvicorn with reload semantics; file watching on `apps/api/` triggers restart |

The asyncpg URL is a stable literal because the postgres password and host port are both pinned via `AddParameter` and `WithHostPort` respectively. No callback bridge needed.

### `web`

| Property | Value |
|---|---|
| Aspire resource type | `AddNextJsApp("web", "../web")` |
| Browser logs | `.WithBrowserLogs()` — pipes the dev server's browser console into the Aspire dashboard |
| Package manager | npm (Aspire default for `AddNextJsApp`) |
| Working directory | `../web` (relative to `apps/apphost/`) |
| Host port | `3000` (via `WithHttpEndpoint(port: 3000)`) |
| API reference | `.WithReference(api)` |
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
    participant Mig as migrate (one-shot)
    participant Seed as seed (one-shot, idempotent)
    participant API as api (uvicorn)
    participant Web as web (next dev)
    participant Dash as Dashboard

    Dev->>AppHost: aspire run --project apps/apphost
    AppHost->>Dash: bind https://bryggeriet.dev.localhost:17000
    AppHost->>PG: docker run postgres:16 (with data volume, password param)
    PG-->>AppHost: container healthy
    AppHost->>Mig: spawn `uv run alembic upgrade head` (cwd=../api)
    Note over Mig: env: BRYGGERIET_DATABASE_URL
    Mig-->>AppHost: exit 0 (schema at head)
    AppHost->>Seed: spawn `uv run python -m bryggeriet_api.seed` (cwd=../api)
    Note over Seed: env: BRYGGERIET_DATABASE_URL<br/>(checks marker user → no-op or insert)
    Seed-->>AppHost: exit 0 (fixtures present)
    AppHost->>API: spawn `uv run uvicorn bryggeriet_api.main:app` (cwd=../api)
    Note over API: env: BRYGGERIET_DATABASE_URL,<br/>ConnectionStrings__bryggeriet
    API->>API: poll /healthz until 200
    API-->>AppHost: HTTP listener on :8000
    AppHost->>Web: spawn `next dev` via AddNextJsApp (cwd=../web)
    Note over Web: env: API_INTERNAL_URL=http://localhost:8000
    Web-->>AppHost: HTTP listener on :3000
    AppHost-->>Dev: dashboard URL printed
    Dev->>Dash: open https://bryggeriet.dev.localhost:17000
```

`.WaitFor(db)` orders `migrate` after the database; `.WaitForCompletion(migrate)` orders `seed` after migrations apply; `.WaitForCompletion(seed)` orders the api after fixtures load. The web starts in parallel with the api and tolerates the api not yet being ready (a save-triggered HMR retries on the next request, and the dashboard shows the connection-refused error in the meantime).

---

## Operational Notes

### Dashboard URL

`https://bryggeriet.dev.localhost:17000` — the `*.dev.localhost` TLD resolves to `127.0.0.1` so cookies, CORS, and host headers behave as they would for a real subdomain in production. Every resource appears as a row with status, log tail, endpoint URLs, environment-variable panel, and (for the api) the live `/healthz` status. Run `dotnet dev-certs https --trust` once per machine to clear the browser cert warning.

### Postgres UI

pgAdmin is **not** wired up by default. The Aspire dashboard provides a resource-inspection view for the Postgres container (rows: status, connection string, environment). For ad-hoc SQL, `psql` is on `PATH` via the Nix flake:

```bash
PGPASSWORD=bryggeriet psql -h localhost -p 5432 -U postgres -d bryggeriet
```

Add `.WithPgAdmin()` to the postgres resource in `AppHost.cs` if you want the pgAdmin UI as a sidecar.

### Data persistence

The Postgres container uses `WithDataVolume()`, which creates a named Docker volume scoped to the AppHost project. Stopping the AppHost (Ctrl-C) leaves the volume intact; the next `dotnet run` mounts the same volume and the database is exactly where you left it.

### Resetting state

To start from an empty database:

```bash
docker volume ls | grep bryggeriet     # find the volume name
docker volume rm <volume-name>          # remove it
aspire run --project apps/apphost      # next startup recreates the volume,
                                       # re-runs migrate, and re-seeds fixtures
```

The `seed` resource is idempotent (it checks for a marker user and exits 0 on subsequent runs), so this gives you a clean slate without needing to touch the AppHost.

### Hot reload

Two independent watchers run simultaneously:

- **API:** uvicorn (launched by `AddUvicornApp`) watches `apps/api/` and restarts the Python process on file save.
- **Web:** Next.js's dev server HMRs `apps/web/` on save.
- **AppHost:** editing `apps/apphost/AppHost.cs` requires re-running `dotnet run`. There is no `dotnet watch` story for the AppHost itself.

### Preview-marked APIs

Three Aspire 13 features used here are preview-marked and silenced via `<NoWarn>` in the csproj:

- `ASPIRECERTIFICATES001` — `.WithoutHttpsCertificate()` (the Python app does not ship an HTTPS cert; Aspire surfaces this as a preview-only acknowledgement)
- `ASPIREJAVASCRIPT001` — `AddNextJsApp(...)` (the JavaScript hosting integration is preview)
- `ASPIREBROWSERLOGS001` — `.WithBrowserLogs()` (the browser-log pipe is preview)

These are stable in everyday use; the suppression sits in `<NoWarn>` rather than per-call pragma so the AppHost remains scannable.

---

## Implementation Considerations

### Connection string bridging

Aspire's `WithReference(db)` (used elsewhere in similar AppHosts) injects `ConnectionStrings__bryggeriet` as ADO.NET-style key=value pairs. SQLAlchemy's asyncpg driver does not parse that format. We sidestep the bridge entirely by pinning the postgres password via `AddParameter("postgres-password", "bryggeriet", secret: true)` and the host port via `WithHostPort(5432)`. The resulting asyncpg URL — `postgresql+asyncpg://postgres:bryggeriet@localhost:5432/bryggeriet` — is a stable literal in `AppHost.cs`. There is one source of truth (the parameter value) and one consumer (the env injection on `api`).

If the password ever needs rotation or the URL needs to differ from the literal (e.g. running multiple Bryggeriets side-by-side), swap the literal for an Aspire reference expression that interpolates the parameter:

```csharp
.WithEnvironment(
    "BRYGGERIET_DATABASE_URL",
    ReferenceExpression.Create(
        $"postgresql+asyncpg://postgres:{postgresPassword}@localhost:{postgresPort}/bryggeriet"))
```

For v1 the literal is fine and is more scannable.

### No OTel collector

Aspire's dashboard has built-in OTLP ingestion and traces .NET services natively. The Python and Node services here emit nothing over OTLP — we have not instrumented them, in line with the deferral in [ADR 0007](../adr/0007-defer-observability.md). The dashboard's "Console logs" pane still streams stdout/stderr from each process, which is sufficient for local debugging. Revisit if the deferral triggers in ADR 0007 fire.

### Friend-contributor onboarding

The Nix dev shell ([ADR 0006](../adr/0006-dependency-management.md)) provisions `dotnet`, `uv`, and `node` on `PATH`. The expected first-time sequence is:

```bash
direnv allow            # one-time, on first cd into the repo
cd apps/apphost
dotnet run              # full stack up, dashboard at https://bryggeriet.dev.localhost:17000
```

No `pip install`, no `npm install` invoked by hand, no `psql` to provision a database. `uv run` populates the API venv on first use, `next dev` triggers Next.js to set itself up, and Aspire pulls the Postgres image on first run. Subsequent runs are immediate.

### .NET SDK as a hard dependency

The AppHost requires the **.NET 10 SDK** at runtime (Aspire 13 targets `net10.0`). The Nix flake handles this transparently via `pkgs.dotnet-sdk_10`, but contributors outside the flake (or running on a machine where `nix develop` is not active) will see `dotnet: command not found` or a runtime mismatch. The README at `apps/apphost/README.md` lists the prerequisites explicitly so the failure mode is obvious.
