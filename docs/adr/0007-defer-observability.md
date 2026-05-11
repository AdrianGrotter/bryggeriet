# 0007: Defer Observability

**Status:** Proposed

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

**Related ADRs:**
- [0001: System Architecture Overview](0001-system-architecture-overview.md)
- [0005: Deployment Topology](0005-deployment-topology.md)

---

## Context

The initial direction was a full OpenTelemetry stack: `@vercel/otel` in the Next.js app, the OpenTelemetry Python SDK with FastAPI instrumentation in the api, an OTLP exporter on each side, and a free-tier backend (Grafana Cloud or similar) collecting traces, logs, and metrics. The intent was reasonable in the abstract — distributed traces correlate web and api requests, custom metrics enable dashboards, and structured logs become queryable instead of grep-able.

On closer look, the cost/benefit does not line up for v1:

- **Vercel's OTel ingestion is Pro-only.** Vercel Drains (the native OTLP forwarder) costs $20/mo plus $0.50/GB; we are on the hobby tier and have no other reason to upgrade.
- **A free third-party backend adds an external dependency.** Grafana Cloud's free tier is generous (10k metrics, 50 GB traces, 50 GB logs, 14-day retention), but it is another account, another set of credentials, another status page during an outage.
- **Serverless-flavored OTel SDKs have flush ergonomics.** `BatchSpanProcessor` is the default everywhere, and it is the wrong default in a serverless runtime where the function may exit before the batch flushes. The right answer is `SimpleSpanProcessor` plus a force-flush in the shutdown path, which is fiddly to get right.
- **The app has no SLOs.** It is a friend-group CRUD tool with no latency target, no error budget, and no on-call rotation. The marginal value of distributed traces today is low.

The previously discussed plan was "full OTel". This ADR documents the reversal so future-you (or future-Claude) does not re-litigate the same trade-off in three months.

---

## Decision

We defer OpenTelemetry adoption. For v1:

1. **No `@vercel/otel`** in the Next.js web app. No `instrumentation.ts`. No OTel resource attributes.
2. **No OpenTelemetry Python SDK** in the FastAPI api. No `opentelemetry-instrumentation-fastapi`. No OTLP exporter dependency.
3. **No OTLP collector, no observability backend, no observability vendor account.**
4. **Vercel's native log dashboard is the observability surface.** Per-function runtime logs for the api project. Server-side request logs for the web project. Speed Insights and Web Analytics are available if we want them on the web side; they have no api equivalent.
5. **Structured logging at the application level is still desired.** Log records are JSON with consistent fields (`event`, `user_id`, `recipe_id`, `brew_id`, etc.), written to stdout, captured by Vercel. The library choice (e.g. `structlog` on the Python side, a pino wrapper on the Node side) is an implementation detail and is not blocking on this ADR.

---

## Rationale

### Why defer rather than adopt now?

Adoption cost: roughly a half-day of integration time, a recurring monthly bill (Vercel Pro tier or a third-party backend account), and a permanent dependency on an external observability vendor. Benefit forgone at our scale: distributed traces we cannot act on, custom metrics we have no dashboards for, log/trace correlation we do not currently need to debug anything we cannot already debug from the Vercel log dashboard. The deferral is not "we don't care about observability"; it is "the OTel-shaped upgrade is not where the next hour of effort should go".

### Why not just adopt Vercel's free observability tier?

That *is* what we are doing. Vercel's runtime log dashboard, Speed Insights, and Web Analytics are the v1 observability tools. What we are declining is the OTel-shaped *additional* layer on top — the SDK, the exporter, the collector, the backend. The free Vercel surface is sufficient for the questions we currently ask ("did this request succeed?", "how slow was this route?").

### Why mention this in an ADR instead of silently not doing it?

Because the previously discussed plan was full OTel. Without this ADR, the next contributor (or the next Claude) reads ADR 0001 and the design specs, sees nothing about observability, and either re-adopts OTel from scratch or assumes there is a hidden one already wired up. Documenting the reversal closes that ambiguity and lists the explicit signals that should reopen the decision.

---

## Consequences

### Positive

1. **Zero observability operational cost**: no monthly bill, no token rotation, no vendor account.
2. **Zero observability vendor lock-in**: no exporter pinned to a backend, no resource attributes shaped for a specific UI.
3. **No serverless OTel-flush gymnastics**: we avoid the `BatchSpanProcessor`-in-serverless problem entirely while it is not buying us anything.
4. **Less dependency surface area**: fewer packages, smaller cold-start cost on the api function, no `opentelemetry-*` upgrade churn in `uv.lock`.

### Negative

1. **No distributed traces**: cross-service request shape is opaque. Mitigated by the app having only two services and a single request-per-page typical pattern — when something is wrong, it is almost certainly wrong in one of two places.
2. **No custom metrics**: any aggregation ("how many brews started this month") requires running a SQL query or scrolling the log dashboard. There is no precomputed counter.
3. **No log/trace correlation**: when the api logs an error, we cannot click through to the web-side request that triggered it. We correlate by timestamp and user id, manually.
4. **Limited log retention**: Vercel's hobby-tier log retention is short (typically days, not weeks). Long-tail debugging of "what happened last month?" is not possible from the dashboard alone.

### Neutral

1. **Vercel's dashboard ages out logs on the free tier**: when we need longer retention we revisit. Until then, short retention is a feature — the dashboard stays fast and we are not tempted to mine old logs for false patterns.
2. **Structured-logging stays a v1 goal**: we still want JSON log records with consistent fields, because they are useful even without OTel. The structured-logging library choice does not depend on this ADR.

---

## Revisit Triggers

This section is mandatory. Explicit signals that should reopen this ADR:

1. **A prod issue we cannot reproduce locally and which Vercel's logs alone do not resolve within an hour of investigation.** That is the cleanest signal that the missing observability is now blocking us.
2. **We add background jobs, queues, or any multi-service workflow more complex than a single request hitting the api.** Multi-service async paths are exactly what distributed traces exist to make legible.
3. **The friend group grows past ~20 active users.** Statistical reasoning starts to matter at that scale — sampling traces and quantile latency dashboards become worth the integration cost.
4. **We migrate the api off Vercel and lose the free dashboard.** Whatever runtime we move to may not have a comparable built-in observability surface; we may need to bring our own.

---

## Revival Plan

When one of the revisit triggers fires, the implementation path is:

1. **Web side.** Add `@vercel/otel` to `apps/web` and configure `instrumentation.ts` with `serviceName`, `serviceVersion` (git SHA injected at build time), and `deploymentEnvironment` (from `BRYGGERIET_ENVIRONMENT`).
2. **Api side.** Add `opentelemetry-sdk`, `opentelemetry-instrumentation-fastapi`, and `opentelemetry-exporter-otlp-proto-http` to `apps/api/pyproject.toml`. Use `SimpleSpanProcessor` (not `BatchSpanProcessor`) and force-flush in both a FastAPI shutdown hook and a per-request middleware so spans, logs, and metrics ship before the serverless function returns.
3. **Backend.** Provision a Grafana Cloud free-tier stack (most generous free tier with all three signals: 10k metrics, 50 GB traces, 50 GB logs, 14-day retention).
4. **Wiring.** Set the OTLP endpoint and auth token as Vercel env vars on both projects (`OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS`).
5. **Resource attributes.** `service.name`, `service.version` (git SHA), `deployment.environment` (from `BRYGGERIET_ENVIRONMENT`).
6. **Sampling.** 100% locally; parent-based + `TraceIdRatio(0.2)` in production.
7. **Supersede this ADR.** Write a new ADR (`0008-otel-revival.md` or whatever the next number is) describing the adopted configuration, and set this ADR's status to `Superseded by 00NN`.
