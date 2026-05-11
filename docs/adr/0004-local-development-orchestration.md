# 0004: Local Development Orchestration (Aspire)

**Status:** Proposed

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

**Design Specification:** [0004: Local Development Orchestration - Design Specification](../design/0004-local-development-orchestration.md)

**Related ADRs:**
- [0001: System Architecture Overview](0001-system-architecture-overview.md)
- [0006: Dependency Management](0006-dependency-management.md)

---

## Context

Bryggeriet's local stack is three moving pieces: a Postgres 16 container, a FastAPI process started under `uv run uvicorn`, and a Next.js dev server started under `next dev`. Getting all three up — with the right environment wiring between them — used to be three terminal panes, a `psql` to bootstrap the database, and a copy-paste of a connection string into a `.env`. That friction matters for a friends-only app: occasional contributors will not stick around to debug "why doesn't the API see the database".

The wiring is not just startup order. The API needs `BRYGGERIET_DATABASE_URL` in SQLAlchemy async form (`postgresql+asyncpg://...`); the web needs to know where the API is reachable inside the dev host (`API_INTERNAL_URL`); and developers want per-service log streams without `tmux`. We also want one URL that lists every process, lets you click into its logs, and exposes health-check status for ad-hoc inspection.

The forcing function is the friend-contributor onboarding sequence. With the Nix dev shell from [ADR 0006](0006-dependency-management.md) providing the toolchain, the gap between "shell ready" and "stack running" needs to be a single command. Anything more invites bit-rot in a README.

---

## Decision

We use **.NET Aspire 13** as the local-development orchestrator. The AppHost project lives at `apps/apphost/` — a single-file `AppHost.cs` with top-level statements, a `Bryggeriet.AppHost.csproj` using `Aspire.AppHost.Sdk/13.3.0`, targeting `net10.0`. The project is **local-only** — it never deploys, never runs in CI, and is not the production runtime. Production is two Vercel projects ([ADR 0005](0005-deployment-topology.md)).

### Service graph

`AppHost.cs` declares five resources:

1. **`postgres`** — `AddPostgres("postgres", password: postgresPassword).WithImageTag("16").WithHostPort(5432).WithDataVolume()`. The password is pinned via `builder.AddParameter("postgres-password", "bryggeriet", secret: true)` so the API can use a stable asyncpg URL. The container only listens on localhost; the credentials are dev-only. A logical database resource `bryggeriet` is added via `postgres.AddDatabase("bryggeriet")`.

2. **`migrate`** — `AddExecutable("migrate", "uv", "../api", "run", "alembic", "upgrade", "head")` with `.WaitFor(db)` and the `BRYGGERIET_DATABASE_URL` env injected. One-shot resource that exits 0 once the schema is current; a no-op on subsequent runs when the migrations table is already at head.

3. **`seed`** — `AddExecutable("seed", "uv", "../api", "run", "python", "-m", "bryggeriet_api.seed")` with `.WaitForCompletion(migrate)`. Inserts two users, two recipes, and a brew with three events. Idempotent — the script checks for a marker user (`adrian@bryggeriet.local`) and exits 0 without doing anything if the marker is present. Local-only; this resource is never declared in any production AppHost.

4. **`api`** — `AddUvicornApp("api", "../api", "bryggeriet_api.main:app").WithUv().WithoutHttpsCertificate()`. Bound to an HTTP endpoint on port 8000 and a `/healthz` health check. `.WaitForCompletion(seed)` blocks startup until both migrations and the fixture load have finished — so a developer hitting the UI right after `aspire run` returns sees the seeded recipes immediately. `BRYGGERIET_DATABASE_URL` is injected as the literal `postgresql+asyncpg://postgres:bryggeriet@localhost:5432/bryggeriet` (stable because both ends — the password parameter and the host port — are themselves pinned).

5. **`web`** — `AddNextJsApp("web", "../web").WithBrowserLogs()`. Bound to `.WithReference(api)` and `.WithEnvironment("API_INTERNAL_URL", api.GetEndpoint("http"))`. HTTP endpoint published on port 3000. `WithBrowserLogs()` pipes the dev server's browser-console output into the Aspire dashboard so client-side errors are visible alongside server logs.

The csproj suppresses three Aspire preview warnings via `<NoWarn>`: `ASPIRECERTIFICATES001` (no HTTPS cert on the Python app), `ASPIREJAVASCRIPT001` (`AddNextJsApp` is preview), `ASPIREBROWSERLOGS001` (`WithBrowserLogs` is preview).

### Entry point

```bash
aspire run --project apps/apphost
# (or, equivalently)
cd apps/apphost && dotnet run
```

The Aspire dashboard opens at `https://bryggeriet.dev.localhost:17000`. The `*.dev.localhost` TLD resolves to `127.0.0.1` so cookies, CORS, and host headers behave the same as for a real subdomain in production. Every resource — postgres, api, web — appears in the dashboard with its own log stream, endpoint URLs, environment-variables panel, and health-check status.

### Connection string bridging — by avoidance

Aspire's `WithReference(db)` typically injects `ConnectionStrings__bryggeriet` as ADO.NET-style `Host=...;Port=...;Username=...;Password=...;Database=...` pairs. SQLAlchemy's asyncpg driver requires a URL (`postgresql+asyncpg://user:pass@host:port/db`). The two formats are not interchangeable.

We sidestep the bridge entirely by pinning both ends of the URL: the password via a named Aspire parameter and the host port via `WithHostPort(5432)`. The resulting URL is a stable literal in `AppHost.cs`, with a single source of truth (the parameter value). No async callback, no parsing of ADO pairs.

### Web → API discovery

Two paths reach the API from the web app:

- **Server-side (RSCs, route handlers):** read `process.env.API_INTERNAL_URL` directly. Aspire injects this from `api.GetEndpoint("http")`.
- **Browser-side:** Next.js's existing `/api/*` rewrite in `next.config.ts` proxies through to the same upstream. This keeps browser fetches origin-relative and avoids CORS.

---

## Rationale

### Why Aspire 13 specifically?

Aspire 13 ships first-class integrations for our exact stack: `AddUvicornApp(...).WithUv()` runs FastAPI under `uv run uvicorn` without writing an `AddExecutable` invocation by hand, and `AddNextJsApp(...).WithBrowserLogs()` runs the Next.js dev server with the browser console piped into the dashboard. Earlier Aspire versions had these as community packages or required `AddExecutable` + `AddNpmApp` workarounds; on 13 the wiring is concise and the resources show up in the dashboard with the right labels and health checks.

### Why Aspire over docker-compose?

A `docker-compose.yml` would also start three services, but it would containerize the API and web. We do not want that. The API and web are native dev processes — `uvicorn --reload` and `next dev` — that watch the filesystem and rebuild on save. Containerizing them either breaks file watching (volume mounts on macOS are slow and stat semantics differ) or requires running `uv run` and `next dev` *outside* compose anyway, at which point compose is only running Postgres and we lost the "one command" property.

Aspire's `AddUvicornApp` and `AddNextJsApp` run native processes with proper lifecycle, log capture, and endpoint plumbing — without forcing them into containers. The Postgres container is the one resource that genuinely benefits from being containerized, and Aspire handles that one too via `AddPostgres`. The dashboard's per-service log pane is also dramatically better than `docker compose logs -f` for picking through three concurrent stdout streams.

### Why Aspire over a plain `make dev` / shell script?

A shell script can `concurrently` the three commands. It cannot give you a dashboard, it cannot resolve an endpoint URL from one service and inject it into another's environment, and it cannot show you which process is currently failing without a `tmux` split. Aspire's value over a script is the structured environment graph: "web depends on api" is a declaration, not a `sleep 3` hack.

### Why is Aspire local-only and not the production orchestrator?

Production is Vercel ([ADR 0005](0005-deployment-topology.md)). Vercel deploys the Next.js app and the FastAPI app independently and runs each on its own serverless runtime; there is no host process to orchestrate. Aspire was built for .NET-flavored microservice deployments to Azure / Kubernetes — neither matches our shape. The AppHost project has no Dockerfile and is intentionally absent from any deploy pipeline.

### Why pin the postgres password via a parameter?

`AddParameter("postgres-password", "bryggeriet", secret: true)` lets us hand Aspire a fixed value at AppHost build time while still benefiting from the parameter abstraction (it appears in the dashboard's parameters panel; it can be overridden via user secrets without touching `AppHost.cs`). The resulting asyncpg URL is a literal, so there's no callback to maintain. The trade-off is that the literal needs to track the parameter — but both live in the same six lines of `AppHost.cs`, so the coupling is obvious.

---

## Consequences

### Positive

1. **One-command stack**: `dotnet run` from `apps/apphost/` brings up Postgres, the API, and the web — no terminal juggling.
2. **Per-service log streams**: the Aspire dashboard at `https://bryggeriet.dev.localhost:17000` shows stdout/stderr per resource, with filtering and tail-follow.
3. **Automatic environment wiring**: `WithReference`, `GetEndpoint`, and `WaitFor` propagate the database URL and API URL and order startup without `.env` files or hand-copied secrets.
4. **First-class Python and Node integrations**: `AddUvicornApp().WithUv()` and `AddNextJsApp().WithBrowserLogs()` express what we mean directly — no `AddExecutable` boilerplate.
5. **Native processes for app code**: `uvicorn` and `next dev` run on the host, so file watching, debuggers, and editor integrations work as-is.
6. **Health checks visible**: `.WithHttpHealthCheck("/healthz")` makes the API's readiness a dashboard fact, not a guess.

### Negative

1. **.NET 10 SDK required in the dev shell**: every contributor needs `dotnet` on `PATH` at the .NET 10 level. The Nix flake ([ADR 0006](0006-dependency-management.md)) provides this transparently, but the toolchain footprint is larger than docker-compose-only would be.
2. **Three Aspire APIs are preview-marked**: `AddNextJsApp`, `WithBrowserLogs`, and `WithoutHttpsCertificate` ship in 13.3 with `ASPIRE*001` warnings. We suppress them via `<NoWarn>` in the csproj. The APIs themselves are stable in everyday use; the marking signals that minor signature changes are still possible across patch releases.
3. **Learning curve for non-.NET developers**: contributors who have never touched .NET will see a `.csproj`, NuGet package references, and Aspire-specific resource declarations. The README mitigates this, but the unfamiliarity is real.
4. **Postgres credentials live in two places in AppHost.cs**: the parameter value and the literal asyncpg URL must agree. Both are within six lines of each other and the coupling is obvious, but it's still two strings to keep in sync.

### Neutral

1. **No OTel collector**: Aspire's dashboard ingests OTLP for .NET services natively, but we do not instrument the Python or Node services. The dashboard's stdout/stderr panes are sufficient for local visibility — see [ADR 0007](0007-defer-observability.md) for the broader observability deferral.
2. **Postgres data persists across runs**: `WithDataVolume()` keeps the named volume between `dotnet run` invocations. Resetting the database requires an explicit `docker volume rm`, which is the right default but surprises first-timers.
3. **Aspire restarts processes on AppHost config changes, not on app source changes**: editing `AppHost.cs` requires a fresh `dotnet run`; editing `apps/api/...` or `apps/web/...` is picked up by uvicorn/Next.js hot-reload independently. Two different reload mechanisms coexist.
4. **pgAdmin not wired by default**: the original scaffolding included it as a sidecar; transvoice's apphost does not. We follow the leaner pattern. Add `.WithPgAdmin()` to the postgres resource if you want it.

---

## Future Directions

1. **Reference-expression URL builder.** Replace the literal `BRYGGERIET_DATABASE_URL` with `ReferenceExpression.Create($"postgresql+asyncpg://postgres:{postgresPassword}@localhost:{postgresPort}/bryggeriet")` so the parameter is the only source of truth. Trivial change; deferred only because the literal is more scannable for now.
2. **Container-image building for prod, if we ever leave Vercel.** Aspire 13 can synthesize per-resource container manifests for Kubernetes deployment. Out of scope while [ADR 0005](0005-deployment-topology.md) holds, but the AppHost would be most of the way there.
