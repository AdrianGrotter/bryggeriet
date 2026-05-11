# 0001: System Architecture Overview

**Status:** Proposed

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

**Design Specification:** [0001: System Architecture Overview - Design Specification](../design/0001-system-architecture-overview.md)

**Related ADRs:**
- [0002: Data Model](0002-data-model.md)
- [0003: Authentication & Sessions](0003-authentication-sessions.md)
- [0004: Local Development Orchestration](0004-local-development-orchestration.md)
- [0005: Deployment Topology](0005-deployment-topology.md)
- [0006: Dependency Management](0006-dependency-management.md)
- [0007: Defer Observability](0007-defer-observability.md)

---

## Context

A small group of friends needs to manage homebrew recipes and the individual brews instantiated from them. We want to record ingredients, target gravities, fermentation timelines, and tasting notes, and look up "what did we do last time" without digging through chat history or a shared spreadsheet. An earlier attempt built on a Prisma schema was abandoned before reaching production; this ADR starts fresh.

The forcing functions are economic and social, not technical. The app serves roughly ten users — the friend group and occasional guests. Daily traffic is a handful of requests. The system must cost effectively zero to run, must survive months of inattention between brewing seasons, and must not impose a heavy local-dev burden on friends who occasionally want to contribute a feature or fix a typo.

At the same time, we want the codebase to feel proper — typed schemas end-to-end, real database migrations, real authentication (not a passphrase shared in chat), and a layout that supports growth if the project ever outgrows its friend-group scope. The point is to have fun building it as much as to use it.

### Constraints

- Free-tier-friendly hosting; no fixed monthly bill.
- A single developer maintains it, with occasional drive-by contributions.
- Contributors cannot be asked to install heavy SDKs ad-hoc — the dev shell must be one command.
- Cold starts and short request timeouts are acceptable for a CRUD app at this scale.

---

## Decision

Build Bryggeriet as a three-app monorepo, deploy it all on Vercel, and use .NET Aspire to orchestrate the local dev environment.

### 1. Three-app monorepo

- `apps/api/` — FastAPI backend, deployed as a Vercel Python serverless project.
- `apps/web/` — Next.js 16 App Router frontend, deployed as a Vercel Next.js project.
- `apps/apphost/` — .NET Aspire AppHost, local dev only (never deployed).

### 2. API layer

- **Python 3.13** as the implementation language.
- **FastAPI** for HTTP routing and OpenAPI generation.
- **SQLAlchemy 2.0** with the async ORM API and **asyncpg** as the driver.
- **Alembic** for schema migrations.
- **Pydantic v2** with **pydantic-settings** for request/response models and environment-driven config.
- **argon2-cffi** for password hashing.

### 3. Web layer

- **Next.js 16** (App Router) on **React 19** with **TypeScript 5.9** in strict mode.
- **Tailwind v4** for styling.
- **shadcn/ui** for the component baseline.
- **lucide-react** for icons.

### 4. Database

- **PostgreSQL 16** in all environments. Local dev runs the official `postgres:16` container under Aspire; production uses **Vercel Postgres**.

### 5. Local orchestration

- **.NET Aspire 13 AppHost** (single-file `AppHost.cs`, top-level statements, .NET 10 target). A single `dotnet run` from `apps/apphost/` launches the Postgres container, `uvicorn` for the API (via `AddUvicornApp(...).WithUv()`), `next dev` for the web app (via `AddNextJsApp(...)`), and the Aspire dashboard. Service URLs and connection strings flow from the AppHost into each child process as environment variables.

### 6. Deployment

- Two Vercel projects: **`bryggeriet-web`** (Root Directory `apps/web`, Next.js runtime) and **`bryggeriet-api`** (Root Directory `apps/api`, Python serverless runtime with `apps/api/api/index.py` as the entrypoint). Both projects use the same Vercel Postgres database.

### 7. Dependency management

- **Nix flake** provides the toolchain (uv, Node, .NET SDK, psql client). **uv** manages Python deps; **npm** manages Node deps. Contributors run `nix develop` (or rely on `direnv` via `.envrc`) and have everything they need.

### 8. Workflow

- Commits land directly on `main`, formatted as **Conventional Commits**. No PRs. This is a deliberate trade-off — see Rationale.

### 9. Observability

- Deferred. See [0007: Defer Observability](0007-defer-observability.md).

---

## Rationale

### Why Python for the backend when we deploy on Vercel?

Vercel is Node-native and would happily host a TypeScript backend, but Python is the right language for this project. FastAPI plus Pydantic v2 plus SQLAlchemy gives us schema-typed requests, responses, and ORM models in one cohesive stack. Alembic is a mature, predictable migration tool; the Node-side equivalents (Prisma migrate, Drizzle) are either heavier or less mature for the patterns we want. Python is also more portable than Vercel — if we ever leave the platform, FastAPI + uvicorn + Postgres runs unchanged on Fly.io, Railway, a Hetzner box, or a Raspberry Pi.

The cost is that Vercel Python serverless cold starts run 1–3 seconds and the hobby tier enforces a 10-second wall-clock timeout per request. For a CRUD app used by ten people, both are acceptable: warm requests stay under 100ms, and there is no operation in the domain that legitimately needs more than 10 seconds. If either limit becomes painful we relocate the API to Fly.io and leave the rest of the stack untouched.

### Why split web and api into separate Vercel projects?

Vercel's monorepo support is best when each app is its own Vercel project with its own Root Directory setting. Two projects mean two independent build pipelines: pushing a CSS tweak to the web app doesn't redeploy the Python functions, and an API migration doesn't trigger a Next.js rebuild. Logs, environment variables, and analytics live with the app they belong to. A single Vercel project trying to host both a Next.js app and a Python serverless API would require fighting Vercel's runtime detection and would couple deploy cadences we want decoupled.

### Why .NET Aspire for local dev when nothing else is .NET?

Aspire is the best tool in its category for declarative local orchestration. The AppHost is a small C# program that describes services, their dependencies, their environment variables, and their connection strings; `dotnet run` brings the whole topology up with per-service logs and a browser dashboard. The credible alternative — `docker compose` plus a `Procfile` plus a `Makefile` — works but lacks Aspire's introspection (request traces, log filtering, structured environment inheritance) and requires more glue.

The price is one extra SDK in the dev shell. Because the Nix flake pins it transparently, contributors never type `dotnet` themselves; they just run `nix develop` and `dotnet run`. The AppHost is local-only and never deployed, so it adds zero production surface area.

### Why no PRs?

Single-developer flow most of the time. Self-review on a PR costs more time than it saves at this scale, and the friend-group contributors who occasionally land a change get more value from a clear commit history than from a review queue. Conventional Commits give us a usable log for "what changed since last brewing season" without the PR ceremony. If contributor count grows past two or three regulars, this is the first thing to revisit.

### Why defer observability?

A 10-user app with predictable load does not earn its keep on a traces-and-metrics stack. Vercel's native log dashboard surfaces errors and slow requests, which is the only signal we currently need. See [0007: Defer Observability](0007-defer-observability.md) for the full argument and the triggers that would justify reintroducing OpenTelemetry.

---

## Consequences

### Positive

1. **Zero fixed cost**: Vercel hobby tier plus Vercel Postgres hobby tier covers the projected load without a monthly bill.
2. **Typed end-to-end**: Pydantic on the API, TypeScript on the web, SQLAlchemy on the DB — no hand-rolled glue.
3. **One-command local dev**: `nix develop` then `dotnet run` brings up Postgres, the API, the web app, and a dashboard.
4. **Deploy-and-forget**: Vercel handles TLS, edge routing, scaling-to-zero, and rollback. No servers to patch.
5. **Portable backend**: Pure FastAPI + Postgres runs anywhere if we leave Vercel.
6. **Real migrations**: Alembic gives us reviewable, reversible schema changes from day one.

### Negative

1. **Vercel Python cold starts**: First request after idle is 1–3 seconds. Friends notice it; we live with it.
2. **10-second hobby timeout**: Any single API request must complete within 10 seconds. Long operations need to be designed around this from the start.
3. **No in-process state**: Serverless functions cannot hold sessions, caches, or background jobs in memory. Sessions live in the DB ([0003](0003-authentication-sessions.md)); anything else that wants to be in-memory needs a different home.
4. **Split deployments to keep in sync**: Two Vercel projects mean two sets of environment variables, two build pipelines, and the risk of web and api drifting on a shared contract.
5. **One extra SDK in the dev shell**: .NET SDK is heavier than the rest of the toolchain; Nix hides it but it is still a download on first run.
6. **No PR review safety net**: Single-committer mistakes land on `main` immediately. We accept this for now.

### Neutral

1. **Vercel platform coupling**: Hosting choices (Postgres pooling shape, function entrypoint layout) leak into the codebase. Migration away from Vercel is straightforward but not free.
2. **Conventional commits as the only history discipline**: No PR descriptions, no review threads — the commit log is the entire narrative. Demands a little more care per commit message.
3. **Aspire AppHost is C# code**: Editing the local topology means writing C#. Trivial in practice, but worth noting for contributors who have never opened a `.cs` file.

---

## Future Directions

1. **Friends ACL and sharing**: Recipes and brews are currently global to the friend group. A future iteration could add per-user ownership and explicit sharing.
2. **Mobile client**: An Expo (React Native) client consuming the same FastAPI surface — useful for fermentation-tank-side data entry.
3. **OTel revival**: If traffic or contributor count grows, reintroduce OpenTelemetry per the triggers in [0007: Defer Observability](0007-defer-observability.md).
4. **Background jobs**: Brew timeline notifications (e.g. "your IPA has been in primary for 14 days") would need an off-platform worker or Vercel Cron.
