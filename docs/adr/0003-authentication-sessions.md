# 0003: Authentication & Sessions

**Status:** Proposed

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

**Design Specification:** [0003: Authentication & Sessions - Design Specification](../design/0003-authentication-sessions.md)

**Related ADRs:**
- [0001: System Architecture Overview](0001-system-architecture-overview.md)
- [0002: Data Model](0002-data-model.md)

---

## Context

Bryggeriet is a friends-only homebrew tracking app. The user population is a closed group on the order of tens of people, all of whom know each other out-of-band. We need real authentication — passwords, sessions, the ability to log out a specific device — but we do not need enterprise SSO, federated identity, MFA, or the operational surface area of a hosted IdP like Auth0 or Clerk. Adding a third-party identity provider would be more configuration than code, and would tie a friend-group app to a vendor's free tier.

The deployment is all-on-Vercel: the web project (Next.js 16) and the api project (FastAPI) run as two separate Vercel projects ([ADR 0005](0005-deployment-topology.md)). Both are serverless. That has two consequences for auth. First, we cannot keep session state in process memory — every cold start would forget every login. Sessions must live in the database. Second, the browser will talk to a single origin (`bryggeriet.vercel.app`) thanks to the web project's `/api/*` rewrite to the api project, which means `SameSite=Lax` cookies work without CORS gymnastics. We get same-site cookie semantics for free as long as we keep the rewrite in place.

The shape of the problem is therefore narrower than a generic web-auth ADR. We need: a password storage scheme appropriate for 2026 (Argon2id), a session representation that survives serverless cold starts (DB-backed opaque tokens), and a cookie configuration that works under same-site delivery via Vercel's rewrite. We do not need refresh-token rotation, OAuth flows, or anti-CSRF tokens for v1.

### Constraints

- **Serverless runtime.** No in-memory session store. Each request may hit a fresh worker.
- **Single origin via rewrite.** The browser sees only `bryggeriet.vercel.app`; the api is reached through the web project's `/api/*` rewrite. Cookies set by the api are first-party to the browser.
- **Friend-group scale.** Spam, credential stuffing at scale, and account takeover are low-likelihood threats. Authenticated abuse by a real friend is not in scope — we trust the membership.
- **Async stack.** FastAPI + SQLAlchemy 2.0 async + asyncpg ([ADR 0001](0001-system-architecture-overview.md)). Auth code is async end-to-end.

---

## Decision

1. **Scheme:** email + password. No third-party IdP, no magic links, no OAuth.
2. **Password hashing:** Argon2id via `argon2-cffi`, using `PasswordHasher()` defaults (memory cost 64 MB, time cost 3, parallelism 4). On successful login, call `ph.check_needs_rehash(stored_hash)` and rehash transparently if the parameters have drifted.
3. **Sessions:** opaque random tokens stored in a `sessions` table. Not JWT.
4. **Token format:** `secrets.token_urlsafe(32)` → 43-character URL-safe string. The token is the session row's primary key (`VARCHAR(64)`). The token is stored verbatim in v1 — see Rationale.
5. **Cookie:** name `bryggeriet_session`. Attributes: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age=2592000` (30 days). `Secure` is set when `BRYGGERIET_ENVIRONMENT != "local"`.
6. **Single-origin trick:** the web project's `vercel.json` rewrites `/api/*` to the api project's deployment URL. The browser sees one origin; `SameSite=Lax` cookies set by the api are first-party.
7. **Rolling refresh:** on each authenticated request, if `last_seen_at` is older than 1 day, update `last_seen_at = now()` and `expires_at = now() + 30 days`. Otherwise leave the row untouched. This bounds session-table write traffic to roughly one update per user per day.
8. **Expiry:** any session with `expires_at < now()` is rejected with 401. Lazy deletion on read is acceptable for v1; a sweep cron is a Future Direction.
9. **Logout:** `DELETE FROM sessions WHERE id = ?` and respond with `Set-Cookie: bryggeriet_session=; Max-Age=0`.
10. **CSRF tokens:** not added in v1. `SameSite=Lax` + same-origin via the rewrite + mutations restricted to POST/PUT/DELETE is sufficient.
11. **Rate limiting:** out of scope for v1.
12. **Registration:** open to anyone with the URL in v1. Invite codes are a Future Direction.
13. **Endpoints:** `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`. A FastAPI `current_user` dependency reads the cookie, looks up the session, and returns the user (or raises 401).
14. **`sessions` table:** owned by this ADR/spec. [ADR 0002](0002-data-model.md) links here for the schema.

---

## Rationale

### Why DB-backed sessions over JWT?

JWTs win when statelessness is the dominant concern — multiple independent services that need to verify identity without a shared store, or a desire to avoid round-trips to an auth database. We have neither. We have one api service, one database, and we want server-side revocation (logout that actually invalidates the token everywhere, immediately). JWT revocation is famously awkward: either you keep a denylist in the DB (which negates statelessness), or you accept that logged-out tokens stay valid until expiry. An opaque-token + DB-lookup design gives us revocation for free, lets us add per-session metadata (`user_agent`, `ip_inet`, `last_seen_at`) without rotating signing keys, and costs us one indexed point-query per authenticated request. At our scale that is not a bottleneck.

### Why Argon2id over bcrypt?

Argon2id is the OWASP-recommended password hash as of 2025–2026 and won the Password Hashing Competition for exactly this use case. It is memory-hard, which makes GPU/ASIC attacks meaningfully more expensive than against bcrypt. `argon2-cffi` is a maintained Python binding with sensible defaults — we do not need to tune parameters by hand. Bcrypt remains acceptable, but choosing it in 2026 means explaining why we picked the older algorithm; choosing Argon2id needs no explanation.

### Why store the token in the DB instead of a hash of the token?

The "hash the session token" pattern protects against an attacker who reads the sessions table (via SQL injection, a leaked backup, etc.) being able to immediately impersonate every active user. It is a real defense-in-depth measure. We are deferring it because: (a) the database is already protected as a secret store — anyone with read access to `sessions` likely has read access to `users.password_hash` and the `BRYGGERIET_DATABASE_URL` env var, so the marginal defense is small; (b) storing the token directly means logins do not need to hash twice (once for write, once for read on every request); (c) migrating to hashed storage later is a one-Alembic-migration change (add `id_hash` column, compute on next login, drop the plaintext column on the migration after). We accept this trade-off explicitly for v1.

### Why no CSRF tokens?

CSRF is the ability of a third-party site to cause the user's browser to send a state-changing request to our api with cookies attached. Three things mitigate it here without a token:

1. **`SameSite=Lax` on the session cookie.** Browsers do not attach Lax cookies to cross-site POST/PUT/DELETE requests, only to top-level GET navigations. All mutations in Bryggeriet are POST/PUT/DELETE.
2. **Single-origin via the Vercel rewrite.** From the browser's perspective the api is at `bryggeriet.vercel.app/api/*`, same origin as the web app. There is no cross-site request to begin with for in-app interactions.
3. **No GET-mutates endpoints.** GET is read-only across the api.

If we ever add `SameSite=None` (e.g. for an iframe-embedded variant) or expose mutating GET endpoints, we add CSRF tokens at that point.

### Why no rate limiting in v1?

Rate limiting at the friend-group scale defends against a threat that does not exist yet: there is no attacker enumerating credentials against a 20-user app whose URL is not advertised. Adding a rate-limit dependency (Redis, Upstash, or a clever DB-side counter) costs operational surface that does not earn its keep on day one. The day Bryggeriet has a public landing page or appears in a search index, this becomes urgent. Until then it is busywork.

---

## Consequences

### Positive

1. **Real revocation.** Logout immediately invalidates the session everywhere. No denylist gymnastics.
2. **Per-session observability.** `user_agent`, `ip_inet`, `last_seen_at` columns let us build a "your active sessions" view later with no schema change.
3. **No CORS in production.** Single-origin via the rewrite means the api never sets CORS headers in prod. One fewer source of mysterious 403s.
4. **Modern password hashing.** Argon2id defaults are appropriate for 2026; we will not need to revisit this until parameter recommendations shift.
5. **Cookie config is environment-aware.** `Secure` toggles correctly between `local` and deployed environments without per-route branching.

### Negative

1. **DB hit per authenticated request.** Every protected endpoint pays one indexed `SELECT` against `sessions`, and occasionally one `UPDATE` for the rolling refresh. At our scale this is invisible; at 100× our scale it becomes worth caching.
2. **Session rows accumulate without a sweeper.** Expired sessions are rejected at read time but the rows stay. For a friend-group app this is at most kilobytes per year; we still note it as technical debt with a sweep cron in Future Directions.
3. **Password stuffing is not rate-limited.** A determined attacker with a leaked credential list can hit `/api/auth/login` as fast as the platform allows. The threat is low for a non-public app, but it is a real gap.
4. **Tokens stored verbatim.** A DB read-only leak is a session-takeover leak. Defense-in-depth (hashed token storage) is deferred.
5. **No invite codes.** Anyone who learns the URL can create an account. Acceptable now because the URL is not advertised; not acceptable forever.

### Neutral

1. **One auth scheme, no escape hatch.** No OAuth, no magic links, no MFA. Adding any of these is a future ADR, not a config flag.
2. **Cookie name is product-branded.** `bryggeriet_session` is more discoverable than a generic `session`. This is intentional — easier to diagnose in DevTools, harder to confuse with another app's cookie in a multi-tab session.
3. **Rolling refresh trades freshness for write traffic.** A user who is active continuously for a week sees roughly 7 session-row updates, not thousands.

---

## Future Directions

1. **Invite codes.** A `signup_invites` table; `POST /api/auth/register` requires a valid unused code. Trivial extension when needed.
2. **Rate limiting.** Per-IP and per-email throttling on `/api/auth/login` and `/api/auth/register`. Likely backed by Upstash Redis given the all-on-Vercel deployment.
3. **CSRF tokens.** Needed only if we add `SameSite=None` cookies (e.g. iframe embedding) or a cross-origin frontend.
4. **Password reset flow.** Email-based reset with a single-use, time-bounded token. Out of scope until the friend group asks for it.
5. **Second factor.** TOTP via `pyotp`, stored as a per-user secret. Probably overkill at friend-group scale, but the door is open.
6. **Session sweep cron.** A daily Vercel Cron Function that runs `DELETE FROM sessions WHERE expires_at < now()`. Cheap and obvious; deferred only because lazy deletion suffices for now.
7. **Hashed token storage.** Migrate `sessions.id` to store `sha256(token)` and never persist the plaintext token. One Alembic migration.
