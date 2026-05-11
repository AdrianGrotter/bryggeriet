# 0001: System Architecture Overview - Design Specification

**Related ADR:** [0001: System Architecture Overview](../adr/0001-system-architecture-overview.md)

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

---

## Overview

This spec covers the cross-cutting architecture of Bryggeriet: the monorepo layout, the production service topology, the request flows in production and local dev, and the technology stack with version pins. It is the umbrella for the per-subsystem specs that follow.

### Related Documents

- [0002: Data Model - Design Specification](0002-data-model.md)
- [0003: Authentication & Sessions - Design Specification](0003-authentication-sessions.md)
- [0004: Local Development Orchestration - Design Specification](0004-local-development-orchestration.md)

---

## Module Structure

```
bryggeriet/
├── apps/
│   ├── api/             # FastAPI + SQLAlchemy + Alembic; Vercel Python serverless target
│   ├── web/             # Next.js 16 App Router (React 19); Vercel Next.js target
│   └── apphost/         # .NET Aspire AppHost; local dev only
├── bruno/               # Bruno API test collection (manual exploration)
├── docs/
│   ├── adr/             # Architecture Decision Records
│   ├── design/          # Design specifications
│   └── README.md        # Doc index, grouped by topic
├── flake.nix            # Nix dev shell (uv, Node, .NET SDK, psql)
├── .envrc               # direnv hook for the Nix shell
├── vercel.json          # Root Vercel config (no-op; per-app vercel.json files do the work)
└── README.md
```

Each app under `apps/` owns its own build and deploy lifecycle. The two deployable apps (`api`, `web`) have a Vercel project pointing at them via Root Directory; `apphost` is never deployed.

---

## Service Topology

Production runs entirely on Vercel. The browser only ever talks to the web project's origin; `/api/*` is rewritten at the edge to the Python serverless project, which keeps the cookie same-origin and avoids CORS.

```mermaid
graph TB
    Browser[Browser]

    subgraph Vercel
        subgraph WebProject["bryggeriet-web (Next.js)"]
            Edge[Vercel Edge / Rewrite]
            Next[Next.js App Router<br/>server components + route handlers]
        end

        subgraph ApiProject["bryggeriet-api (Python serverless)"]
            Fn[FastAPI function<br/>apps/api/api/index.py]
        end

        Postgres[(Vercel Postgres<br/>PostgreSQL 16)]

        Logs[Vercel Logs Dashboard]
    end

    Browser -->|HTTPS| Edge
    Edge -->|same-origin page| Next
    Edge -->|/api/* rewrite| Fn
    Next -->|server-side fetch| Fn
    Fn -->|asyncpg via pooled URL| Postgres

    Next -.->|stdout/stderr| Logs
    Fn -.->|stdout/stderr| Logs
```

The web project owns the public origin. Calls to `/api/*` are rewritten to the api project, so from the browser's point of view there is one origin and no CORS to configure. Server components and route handlers inside Next.js also call the api project — usually over the same `/api/*` rewrite, though direct project-to-project HTTP is available if needed.

---

## Request Flow (production)

Representative authenticated `GET /api/recipes` request from a logged-in friend's browser. The session cookie travels alongside the rewrite and lands at the Python function unchanged.

```mermaid
sequenceDiagram
    participant Browser
    participant Edge as Vercel Edge<br/>(web project)
    participant Next as Next.js App Router
    participant Fn as FastAPI function<br/>(api project)
    participant DB as Vercel Postgres

    Browser->>Edge: GET /recipes<br/>Cookie: bryggeriet_session=...
    Edge->>Next: page request
    Next->>Edge: server-side fetch GET /api/recipes<br/>forwards bryggeriet_session cookie
    Edge->>Fn: rewrite /api/recipes -> serverless invoke<br/>Cookie: bryggeriet_session=...
    Fn->>DB: SELECT session WHERE token=hash($cookie)
    DB-->>Fn: session row (user_id, expires_at)
    Fn->>DB: SELECT recipes WHERE owner=...
    DB-->>Fn: rows
    Fn-->>Edge: 200 application/json
    Edge-->>Next: response
    Next-->>Browser: rendered page (HTML + data)
```

Because the browser never crosses an origin boundary, CORS does not apply — the `/api/*` rewrite is plain same-origin from its perspective. Server components can also call the api directly using the rewrite path, keeping one code path for "fetch from the api" regardless of whether the caller is the browser or a server component.

---

## Request Flow (local dev)

`dotnet run` from `apps/apphost/` brings up the entire stack. Aspire injects the Postgres connection string and the API base URL into the downstream processes as environment variables, so neither the API nor the web app hardcodes ports or hostnames.

```mermaid
sequenceDiagram
    participant Dev as Developer shell
    participant Aspire as Aspire AppHost
    participant PG as postgres:16 container<br/>(port 5432)
    participant API as uvicorn<br/>(port 8000)
    participant Web as next dev<br/>(port 3000)
    participant Browser

    Dev->>Aspire: dotnet run
    Aspire->>PG: docker run postgres:16
    PG-->>Aspire: ready (healthcheck)
    Aspire->>API: spawn uvicorn<br/>env: DATABASE_URL=postgresql+asyncpg://...
    API-->>Aspire: listening on :8000
    Aspire->>Web: spawn next dev<br/>env: API_BASE_URL=http://localhost:8000
    Web-->>Aspire: listening on :3000

    Browser->>Web: GET http://localhost:3000/recipes
    Web->>API: rewrite /api/* -> http://localhost:8000<br/>forwards bryggeriet_session cookie
    API->>PG: SQLAlchemy async query
    PG-->>API: rows
    API-->>Web: 200 JSON
    Web-->>Browser: rendered page
```

The Aspire dashboard runs alongside on its own port and exposes per-service logs and an environment-variable view. Hot reload is independent per service — saving a `.py` file restarts uvicorn; saving a `.tsx` file triggers Next.js HMR.

---

## Technology Stack

### Core Dependencies

- **Python 3.13**: API implementation language.
- **FastAPI** (v0.115+): HTTP routing, dependency injection, and OpenAPI generation.
- **SQLAlchemy 2.0+**: async ORM; declarative `Mapped[...]` style models.
- **asyncpg** (v0.30+): PostgreSQL driver under SQLAlchemy.
- **Alembic** (v1.13+): schema migrations.
- **Pydantic v2** with **pydantic-settings**: request/response models and environment-driven config.
- **argon2-cffi** (v23+): Argon2id password hashing.
- **Next.js 16.2** App Router on **React 19.2**: web framework.
- **TypeScript 5.9** in strict mode: web implementation language.
- **Tailwind CSS v4.2**: styling.
- **shadcn/ui**: component baseline.
- **lucide-react**: icons.
- **PostgreSQL 16**: database, identical major version locally and in production.
- **.NET Aspire 13.3** (targets .NET 10): local orchestration (AppHost only).
- **uv** (latest): Python dependency manager.
- **Nix flake**: dev shell pinning uv, Node, .NET SDK, and psql.

### Integration Points

- **Vercel Postgres**: cloud-hosted PostgreSQL 16, accessed via the pooled URL for request-path traffic and the non-pooled URL for Alembic.
- **Vercel Edge**: hosts the `/api/*` rewrite from the web project to the api project.
- **Vercel native logs**: the only observability sink; see [0007: Defer Observability](../adr/0007-defer-observability.md).

---

## Implementation Considerations

### Serverless cold starts

Vercel Python serverless cold-starts the FastAPI function in 1–3 seconds after idle. Warm invocations are sub-100ms. For a friend-group app, the cold start is annoying but tolerable; we do not pre-warm and we do not pay for an always-on plan. If cold starts become a usability issue, the first mitigation is moving the API to Fly.io (no other component changes), not buying Vercel Pro.

### No in-process state

The serverless runtime gives no guarantees about which invocation gets which container. Anything that needs to persist across requests goes in PostgreSQL. Sessions are the obvious case (see [0003: Authentication & Sessions](0003-authentication-sessions.md)), but the same rule applies to rate-limit counters, caches, or anything else that might tempt a developer to reach for an in-process dict.

### DB connection management

Vercel Postgres exposes two connection strings: a **pooled** URL backed by PgBouncer in transaction mode, and a **non-pooled** URL that opens a direct connection to the database. The api function uses the pooled URL — opening a fresh SQLAlchemy `AsyncEngine` per invocation is fine because PgBouncer keeps the real connections warm. Alembic uses the non-pooled URL because session-level features (advisory locks, prepared statements) do not survive transaction-mode pooling.

### Build and deploy isolation

Each Vercel project sets its **Root Directory** to its app (`apps/web` or `apps/api`). Combined with Vercel's path-based build skipping, only changes under that directory trigger a rebuild for that project. A root `vercel.json` declares `ignoreCommand: exit 0` (or equivalent) to prevent the root from ever building anything itself — the root project exists only as a holding pen if Vercel ever auto-discovers it.

### Local-prod parity

Aspire runs the official `postgres:16` Docker image, matching Vercel Postgres' major version. The asyncpg URL scheme (`postgresql+asyncpg://`) is identical in both environments — only the host, credentials, and pooling shape differ. Application code does not branch on environment; the connection string is injected and used as-is.

### Documentation

Subsystem detail lives in paired ADR + design-spec documents: [0002: Data Model](0002-data-model.md) for the schema, [0003: Authentication & Sessions](0003-authentication-sessions.md) for auth, and [0004: Local Development Orchestration](0004-local-development-orchestration.md) for the Aspire AppHost. The top-level [docs README](../README.md) groups everything by topic.
