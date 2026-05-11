# Documentation

This documentation covers architectural decisions and technical designs for the Bryggeriet project — a friends-only homebrew tracking app.

## Quick Reference

- **[Architecture Decision Records (ADRs)](adr/)** - Context, decisions, rationale, and consequences of architectural choices.
- **[Design Specifications](design/)** - Detailed technical specifications with schemas, diagrams, and implementation guidance.

## Documentation by Topic

### Architecture Overview

The umbrella ADR pinning the three-app monorepo (FastAPI API, Next.js web, .NET Aspire AppHost) deployed all-on-Vercel with Vercel Postgres. The paired spec carries the service topology, request flows, and module layout.

- **System Architecture Overview** - Three-app monorepo with FastAPI + Next.js + .NET Aspire local orchestration, deployed as two Vercel projects backed by Vercel Postgres.
  - ADR: [0001-system-architecture-overview](adr/0001-system-architecture-overview.md)
  - Design Spec: [0001-system-architecture-overview](design/0001-system-architecture-overview.md)

### Data Model

The relational schema for recipes, brews, fermentation logs, and tasting notes. SQLAlchemy 2.0 async models with Alembic migrations against PostgreSQL 16.

- **Data Model** - Recipe and brew entities, schema definitions, and migration conventions.
  - ADR: [0002-data-model](adr/0002-data-model.md)
  - Design Spec: [0002-data-model](design/0002-data-model.md)

### Authentication & Sessions

Email/password authentication with Argon2id password hashing and DB-backed opaque session cookies. No JWTs — session lookup is a single indexed query.

- **Authentication & Sessions** - Argon2id passwords, opaque session tokens, `bryggeriet_session` cookie, DB-backed session store.
  - ADR: [0003-authentication-sessions](adr/0003-authentication-sessions.md)
  - Design Spec: [0003-authentication-sessions](design/0003-authentication-sessions.md)

### Local Development

.NET Aspire AppHost orchestrates a Postgres container, the uvicorn API, and `next dev` under a single `dotnet run`. The Aspire dashboard provides per-service logs and inspection.

- **Local Development Orchestration** - Aspire AppHost wires Postgres container + uvicorn + next dev with one command.
  - ADR: [0004-local-development-orchestration](adr/0004-local-development-orchestration.md)
  - Design Spec: [0004-local-development-orchestration](design/0004-local-development-orchestration.md)

### Deployment

Two Vercel projects — `bryggeriet-web` (Next.js) and `bryggeriet-api` (Python serverless) — both backed by Vercel Postgres. Per-app `Root Directory` settings keep build cadences independent.

- **Deployment Topology** - Vercel web + Vercel Python serverless API + Vercel Postgres.
  - ADR: [0005-deployment-topology](adr/0005-deployment-topology.md)

### Dependency Management

Nix flake provides the toolchain (uv, Node, .NET SDK, psql); uv manages Python deps; npm manages Node deps. Friends do not install heavy tooling — they `nix develop` (or use direnv) and go.

- **Dependency Management** - Nix flake + uv + npm; reproducible dev shell across macOS and Linux.
  - ADR: [0006-dependency-management](adr/0006-dependency-management.md)

### Observability

Deferred. Vercel's native log dashboard is sufficient for a 10-user friend-group app. The ADR records the deferral and the triggers that would justify revisiting it.

- **Defer Observability** - No OTel, no custom logging stack; rely on Vercel logs. Revisit triggers documented in the ADR.
  - ADR: [0007-defer-observability](adr/0007-defer-observability.md)

### UI Conventions

Behavioral contracts every page in `apps/web/` honors — ownership rules, form-serialization patterns, status-transition gating, server-fetch contracts, status badge colors. The audience is **Claude Design** (or any redesigner): visuals are negotiable, the behavior described here is not. Each page also has a short intent header at the top of its `page.tsx`.

- **UI Conventions** - Cross-cutting rules that survive a UI redesign.
  - Doc: [ui-conventions](design/ui-conventions.md)

---

## Authoring conventions

Docs use the paired ADR + design-spec format. The ADR carries the *why*; the design spec carries the *what* and *how*. See `~/.claude/skills/adr-author/SKILL.md` for the house style — header order, status values, mermaid conventions, Positive/Negative/Neutral consequences, and cross-reference rules.

Numbering starts at `0001` and is monotonic; never skip or reuse a number. A paired ADR and design spec share the same number and slug (e.g. `adr/0003-authentication-sessions.md` and `design/0003-authentication-sessions.md`). Cross-references use relative paths.
