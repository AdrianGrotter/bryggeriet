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

Bryggeriet's local stack is three moving pieces: a Postgres 16 container, a FastAPI process started under `uv run uvicorn`, and a Next.js dev server started under `npm run dev`. Getting all three up — with the right environment wiring between them — used to be three terminal panes, a `psql` to bootstrap the database, and a copy-paste of a connection string into a `.env`. That friction matters for a friends-only app: occasional contributors will not stick around to debug "why doesn't the API see the database".

The wiring is not just startup order. The API needs `BRYGGERIET_DATABASE_URL` in SQLAlchemy async form (`postgresql+asyncpg://...`); the web needs to know where the API is reachable inside the dev host (`API_INTERNAL_URL`); and developers want per-service log streams without `tmux`. We also want one URL that lists every process, lets you click into its logs, and exposes the database UI for ad-hoc inspection.

The forcing function is the friend-contributor onboarding sequence. With the Nix dev shell from [ADR 0006](0006-dependency-management.md) providing the toolchain, the gap between "shell ready" and "stack running" needs to be a single command. Anything more invites bit-rot in a README.

---

## Decision

We use **.NET Aspire 9** as the local-development orchestrator. The AppHost project lives at `apps/apphost/` (`Bryggeriet.AppHost.csproj` + `Program.cs`) and is **local-only** — it never deploys, never runs in CI, and is not the production runtime. Production is two Vercel projects ([ADR 0005](0005-deployment-topology.md)).

### Service graph

`Program.cs` declares three resources:

1. **`postgres`** — `AddPostgres("postgres").WithImage("postgres", "16")`, persisted via `WithDataVolume()`, with `WithPgAdmin()` as a sidecar UI. Trivial localhost-only credentials (`bryggeriet`/`bryggeriet`/`bryggeriet`) are committed in `Program.cs` and are not used anywhere real. A logical database resource `bryggeriet` is added via `postgres.AddDatabase("bryggeriet")`.
2. **`api`** — `AddExecutable(name: "api", command: "uv", workingDirectory: "../api", "run", "uvicorn", "bryggeriet_api.main:app", "--reload", "--port", "8000")`. Bound to `WithReference(db)` so Aspire injects `ConnectionStrings__bryggeriet`, plus an explicit `WithEnvironment("BRYGGERIET_DATABASE_URL", "postgresql+asyncpg://...")` (see *Connection string bridging* below). HTTP endpoint published on `8000` via `WithHttpEndpoint(port: 8000, name: "http")`.
3. **`web`** — `AddNpmApp(name: "web", workingDirectory: "../web", scriptName: "dev")`. Bound to `WithReference(api)` and `WithEnvironment("API_INTERNAL_URL", api.GetEndpoint("http"))`. HTTP endpoint published on `3000` via `WithHttpEndpoint(port: 3000, env: "PORT")`, which sets `PORT=3000` so Next.js binds correctly.

### Entry point

```bash
cd apps/apphost
dotnet run
```

The Aspire dashboard opens at `https://localhost:17000`. Every resource — postgres, pgadmin, api, web — appears in the dashboard with its own log stream, endpoint URLs, and environment variables panel.

### Connection string bridging

Aspire's `WithReference(db)` injects `ConnectionStrings__bryggeriet` using ADO.NET-style `Host=...;Port=...;Username=...;Password=...;Database=...` pairs. SQLAlchemy's async driver expects a URL: `postgresql+asyncpg://user:pass@host:port/db`. The two formats are not interchangeable.

`Program.cs` currently sets `BRYGGERIET_DATABASE_URL` as a hardcoded literal `postgresql+asyncpg://bryggeriet:bryggeriet@localhost:5432/bryggeriet`, matching the credentials it also sets on the Postgres container. This is correct end-to-end but brittle: changing the password in one place silently breaks the other. The intended fix — flagged inline as a `TODO` — is an `EnvironmentCallbackContext` callback that resolves the Aspire-managed connection string at runtime and rewrites it into asyncpg form. The exact callback API has shifted across Aspire 9 previews; we pin the literal until the shape is confirmed against the released 9.x docs.

### Web → API discovery

Two paths reach the API from the web app:

- **Server-side (RSCs, route handlers):** read `process.env.API_INTERNAL_URL` directly. Aspire injects this from `api.GetEndpoint("http")`.
- **Browser-side:** Next.js's existing `/api/*` rewrite in `next.config.ts` proxies through to the same upstream. This keeps browser fetches origin-relative and avoids CORS.

---

## Rationale

### Why Aspire over docker-compose?

A `docker-compose.yml` would also start three services, but it would containerize the API and web. We do not want that. The API and web are native dev processes — `uvicorn --reload` and `next dev` — that watch the filesystem and rebuild on save. Containerizing them either breaks file watching (volume mounts on macOS are slow and stat semantics differ) or requires running `uv run` and `npm run dev` *outside* compose anyway, at which point compose is only running Postgres and we lost the "one command" property.

Aspire's `AddExecutable` and `AddNpmApp` run native processes with proper lifecycle, log capture, and endpoint plumbing — without forcing them into containers. The Postgres container is the one resource that genuinely benefits from being containerized, and Aspire handles that one too via `AddPostgres`. The dashboard's per-service log pane is also dramatically better than `docker compose logs -f` for picking through three concurrent stdout streams.

### Why Aspire over a plain `make dev` / shell script?

A shell script can `concurrently` the three commands. It cannot give you a dashboard, it cannot resolve an endpoint URL from one service and inject it into another's environment, and it cannot show you which process is currently failing without a `tmux` split. Aspire's value over a script is the structured environment graph: "web depends on api" is a declaration, not a `sleep 3` hack.

### Why is Aspire local-only and not the production orchestrator?

Production is Vercel ([ADR 0005](0005-deployment-topology.md)). Vercel deploys the Next.js app and the FastAPI app independently and runs each on its own serverless runtime; there is no host process to orchestrate. Aspire was built for .NET-flavored microservice deployments to Azure / Kubernetes — neither matches our shape. The AppHost project is `IsAspireHost=true`, has no Dockerfile, and is intentionally absent from any deploy pipeline.

---

## Consequences

### Positive

1. **One-command stack**: `dotnet run` from `apps/apphost/` brings up Postgres, pgAdmin, the API, and the web — no terminal juggling.
2. **Per-service log streams**: the Aspire dashboard at `https://localhost:17000` shows stdout/stderr per resource, with filtering and tail-follow.
3. **Automatic environment wiring**: `WithReference` and `GetEndpoint` propagate the database URL and API URL without `.env` files or hand-copied secrets.
4. **Native processes for app code**: `uvicorn --reload` and `next dev` run on the host, so file watching, debuggers, and editor integrations work as-is.
5. **pgAdmin out of the box**: ad-hoc SQL inspection is one click from the dashboard, no extra `docker run`.

### Negative

1. **.NET SDK required in the dev shell**: every contributor needs `dotnet` on `PATH`. The Nix flake ([ADR 0006](0006-dependency-management.md)) provides this transparently, but the toolchain footprint is larger than docker-compose-only would be.
2. **Aspire 9's API surface is still evolving**: `Program.cs` carries four `TODO verify against Aspire 9.x docs` comments where the call signature (executable args, endpoint port naming, async environment callbacks, npm app port wiring) differed across preview releases. We pinned to `9.0.0` and the code compiles; future patch versions may require small fixes.
3. **Learning curve for non-.NET developers**: contributors who have never touched .NET will see a `.csproj`, NuGet package references, and Aspire-specific resource declarations. The README mitigates this, but the unfamiliarity is real.
4. **Connection-string bridging is hardcoded**: `BRYGGERIET_DATABASE_URL` is a string literal that mirrors the Postgres credentials. Changing one without the other breaks the API silently. The planned async callback fix is tracked as a `TODO` in `Program.cs`.

### Neutral

1. **No OTel collector**: Aspire's dashboard ingests OTLP for .NET services natively, but we do not instrument the Python or Node services. The dashboard's stdout/stderr panes are sufficient for local visibility — see [ADR 0007](0007-defer-observability.md) for the broader observability deferral.
2. **Postgres data persists across runs**: `WithDataVolume()` keeps the named volume between `dotnet run` invocations. Resetting the database requires an explicit `docker volume rm`, which is the right default but surprises first-timers.
3. **Aspire restarts processes on AppHost config changes, not on app source changes**: editing `Program.cs` restarts the relevant resource; editing `apps/api/...` or `apps/web/...` is picked up by uvicorn/Next.js hot-reload independently. Two different reload mechanisms coexist.

---

## Future Directions

1. **Async callback for the database URL bridge.** Replace the hardcoded `BRYGGERIET_DATABASE_URL` literal with an `EnvironmentCallbackContext` callback that resolves `db.Resource.ConnectionStringExpression` and rewrites the ADO-style pairs into a `postgresql+asyncpg://...` URL. Single source of truth for credentials.
2. **`migrate` resource for Alembic.** Add an Aspire executable resource that runs `uv run alembic upgrade head` against the running Postgres before the API starts. Right now the dev runs migrations by hand.
3. **`seed-data` resource.** A follow-on resource after `migrate` that inserts a small fixture set (one user, one recipe, one brew with a few events) so a fresh `docker volume rm` followed by `dotnet run` lands you in a usable state instead of an empty database.
4. **Container-image building for prod, if we ever leave Vercel.** Aspire 9 can synthesize per-resource container manifests for Kubernetes deployment. Out of scope while [ADR 0005](0005-deployment-topology.md) holds, but the AppHost would be most of the way there.
