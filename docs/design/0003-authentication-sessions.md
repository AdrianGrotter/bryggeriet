# 0003: Authentication & Sessions - Design Specification

**Related ADR:** [0003: Authentication & Sessions](../adr/0003-authentication-sessions.md)

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

---

## Overview

This spec describes how Bryggeriet authenticates users and manages sessions. It owns the `sessions` table schema, the cookie configuration, the four `/api/auth/*` endpoints, and the FastAPI `current_user` dependency that protects every other authenticated route in the api.

The scheme is email + password with Argon2id hashing and opaque DB-backed session tokens delivered as a same-site cookie. The single-origin trick (Vercel rewrite from the web project's `/api/*` to the api project) is what makes the cookie configuration straightforward.

### Related Documents

- [0001: System Architecture Overview](0001-system-architecture-overview.md)
- [0002: Data Model](0002-data-model.md)
- [0005: Deployment Topology](0005-deployment-topology.md)

---

## Data Model

The `sessions` table is owned by this spec. The `users` table is owned by [0002: Data Model](0002-data-model.md) and only its relevant columns are shown here for context.

### Entity relationships

```
User (1) ──< Session (N)
```

A user has zero or more sessions; deleting a user cascades to delete their sessions.

### Table schemas

#### `users` (owned by [0002: Data Model](0002-data-model.md), shown for context)

| Column        | Type         | Constraints              |
|---------------|--------------|--------------------------|
| id            | BIGINT       | PK                       |
| email         | VARCHAR(320) | UNIQUE NOT NULL          |
| name          | VARCHAR(120) | NOT NULL                 |
| password_hash | VARCHAR(255) | NOT NULL                 |
| created_at    | TIMESTAMPTZ  | NOT NULL DEFAULT now()   |

#### `sessions`

| Column       | Type          | Constraints                                                  |
|--------------|---------------|--------------------------------------------------------------|
| id           | VARCHAR(64)   | PK (the opaque token itself)                                 |
| user_id      | BIGINT        | NOT NULL, FK `users(id)` ON DELETE CASCADE                   |
| created_at   | TIMESTAMPTZ   | NOT NULL DEFAULT now()                                       |
| last_seen_at | TIMESTAMPTZ   | NOT NULL DEFAULT now()                                       |
| expires_at   | TIMESTAMPTZ   | NOT NULL                                                     |
| user_agent   | VARCHAR(500)  | NULL                                                         |
| ip_inet      | INET          | NULL                                                         |

Indexes:

- `CREATE INDEX ix_sessions_user_id ON sessions(user_id);`
- `CREATE INDEX ix_sessions_expires_at ON sessions(expires_at);`

The `user_id` index supports per-user session listings and `ON DELETE CASCADE` performance. The `expires_at` index supports the eventual sweep cron.

---

## Authentication Flows

### Flow 1: Registration

```mermaid
sequenceDiagram
    participant U as Browser
    participant W as Web (Next.js)
    participant A as API (FastAPI)
    participant DB as Postgres

    U->>W: POST /signup form
    W->>A: POST /api/auth/register {name, email, password}
    A->>A: ph.hash(password) — Argon2id
    A->>DB: INSERT INTO users (...) RETURNING id
    DB-->>A: user_id
    A->>A: token = secrets.token_urlsafe(32)
    A->>DB: INSERT INTO sessions (id, user_id, expires_at, ...)
    DB-->>A: ok
    A-->>W: 201 Created · Set-Cookie: bryggeriet_session=<token>; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=2592000
    W-->>U: 201 Created · Set-Cookie (forwarded)
```

The api sets the cookie directly on the response; because the browser sees the api at `bryggeriet.vercel.app/api/*` via the rewrite, the cookie is first-party to `bryggeriet.vercel.app`.

### Flow 2: Authenticated request with rolling refresh

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as API (FastAPI)
    participant DB as Postgres

    U->>A: GET /api/batches · Cookie: bryggeriet_session=<token>
    A->>A: current_user dep extracts cookie
    A->>DB: SELECT * FROM sessions WHERE id = <token>
    DB-->>A: session row
    A->>A: check expires_at > now() else 401
    alt last_seen_at older than 1 day
        A->>DB: UPDATE sessions SET last_seen_at = now(), expires_at = now() + 30d WHERE id = <token>
        DB-->>A: ok
    else recent
        Note over A: skip update (avoid write amplification)
    end
    A->>DB: SELECT * FROM users WHERE id = session.user_id
    DB-->>A: user row
    A->>A: handler runs with current_user
    A-->>U: 200 OK · body
```

The "1 day" threshold is the single tuning knob. Lower it for fresher `last_seen_at`; raise it to reduce writes.

### Flow 3: Logout

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as API (FastAPI)
    participant DB as Postgres

    U->>A: POST /api/auth/logout · Cookie: bryggeriet_session=<token>
    A->>DB: DELETE FROM sessions WHERE id = <token>
    DB-->>A: ok
    A-->>U: 204 No Content · Set-Cookie: bryggeriet_session=; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=0
```

Logout is idempotent: a missing or already-deleted session still returns 204 and still clears the cookie.

---

## Endpoint Specifications

All endpoints live under the api project and are reached from the browser via the web project's `/api/*` rewrite.

### `POST /api/auth/register`

Creates a user, creates a session, sets the cookie.

Request:

```json
{
  "name": "Ada Lovelace",
  "email": "ada@example.com",
  "password": "correct horse battery staple"
}
```

Response: `201 Created`, sets `bryggeriet_session` cookie.

```json
{
  "id": 42,
  "name": "Ada Lovelace",
  "email": "ada@example.com",
  "created_at": "2026-05-11T14:23:00Z"
}
```

Errors: `409 Conflict` if the email is already registered. `422 Unprocessable Entity` on validation failure (missing field, password shorter than 8 characters, malformed email).

### `POST /api/auth/login`

Verifies the password and creates a session.

Request:

```json
{
  "email": "ada@example.com",
  "password": "correct horse battery staple"
}
```

Response: `200 OK`, sets `bryggeriet_session` cookie. Body is the same user shape as `/register`.

Errors: `401 Unauthorized` on bad email-or-password. The error response does not distinguish "no such email" from "wrong password" — both return the same body to avoid leaking which addresses are registered.

Implementation note: after `ph.verify(stored_hash, password)` succeeds, call `ph.check_needs_rehash(stored_hash)`; if true, compute a new hash and update `users.password_hash` in the same transaction as the session insert.

### `POST /api/auth/logout`

Deletes the current session row and clears the cookie. No body.

Request: no body. The session is identified by the cookie.

Response: `204 No Content`, sets `bryggeriet_session=` with `Max-Age=0`.

### `GET /api/auth/me`

Returns the currently authenticated user.

Request: no body. The session is identified by the cookie.

Response: `200 OK`.

```json
{
  "id": 42,
  "name": "Ada Lovelace",
  "email": "ada@example.com",
  "created_at": "2026-05-11T14:23:00Z"
}
```

Errors: `401 Unauthorized` if no cookie, the cookie does not match a session, or the session has expired.

### `current_user` dependency

A FastAPI `Depends`-injectable that:

1. Reads the `bryggeriet_session` cookie from the request.
2. `SELECT`s the matching `sessions` row.
3. Rejects with 401 if missing or `expires_at < now()`.
4. Applies the rolling-refresh update if `last_seen_at` is older than 1 day.
5. `SELECT`s and returns the associated `User` row.

Every protected route in the api takes `current_user: User = Depends(current_user)`.

---

## Implementation Considerations

### Cookie attributes per environment

The cookie's `Secure` flag is set only when `BRYGGERIET_ENVIRONMENT != "local"`. In local development the api is served over HTTP on `localhost`, where `Secure` cookies are silently dropped by the browser. In every other environment (`preview`, `production`, anything Vercel-hosted) the connection is TLS-terminated by Vercel's edge and `Secure` is on. The other attributes — `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age=2592000` — are constant across environments. The cookie name `bryggeriet_session` is also constant.

### Single-origin via rewrite

The web project's `vercel.json` includes a rewrite rule:

```json
{
  "rewrites": [
    { "source": "/api/:path*", "destination": "https://bryggeriet-api.vercel.app/api/:path*" }
  ]
}
```

From the browser's perspective there is one origin: `bryggeriet.vercel.app`. A `fetch("/api/auth/me")` from the Next.js app is a same-origin request; the api response sets a cookie scoped to `bryggeriet.vercel.app`; subsequent requests to `/api/*` carry that cookie automatically. `SameSite=Lax` is correct because the request is same-site by construction.

This also means the api never sets CORS headers in production — there are no cross-origin browser requests to permit. In local development the api may need permissive CORS for direct hits during testing, but the browser-facing path still goes through the Next.js dev server.

### Token entropy

`secrets.token_urlsafe(32)` produces 32 bytes (256 bits) of CSPRNG output, encoded as a 43-character URL-safe base64 string. 256 bits is enormously beyond any brute-force concern: there are more possible tokens than there are atoms in the observable universe, by many orders of magnitude. The session id column is `VARCHAR(64)` to leave headroom for any future token-format change without a schema migration.

### Argon2 rehash on login

`argon2-cffi`'s `PasswordHasher` exposes `check_needs_rehash(hash)`, which returns true when the parameters embedded in the stored hash do not match the current `PasswordHasher` defaults. We call it after `ph.verify(stored_hash, password)` succeeds:

```python
ph.verify(user.password_hash, password)  # raises on mismatch
if ph.check_needs_rehash(user.password_hash):
    user.password_hash = ph.hash(password)
    await session.flush()
```

This means a future bump of Argon2 parameters (`PasswordHasher(memory_cost=...)`) rolls out lazily: every user picks up the new parameters the next time they log in, with no batch migration needed.

### Connection pool friendliness

An authenticated request issues at most two database operations: one `SELECT` on `sessions` (PK lookup, single row), and — at most once per user per day — one `UPDATE` on the same row. Both are point queries on indexed columns. There are no N+1 patterns here; the `current_user` dependency does not fan out. At our scale (tens of users) this is invisible. At larger scale a per-instance `lru_cache` keyed on the token, with a short TTL, would let the api skip the `SELECT` for hot sessions — but we do not need that, and the cache would be per-cold-start anyway in a serverless deployment.

### Error response uniformity

`POST /api/auth/login` returns the same 401 body for "email not found" and "password incorrect". This is a small but real defense against account enumeration, and it costs nothing to implement: the handler runs `ph.verify` against a dummy hash if the user lookup fails, so the response time is also uniform.
