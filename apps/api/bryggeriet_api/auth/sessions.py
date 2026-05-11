"""Server-side session lifecycle helpers.

DB-backed opaque session tokens. See ADR/spec 0003.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address, IPv6Address

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from bryggeriet_api.models import Session

SESSION_LIFETIME = timedelta(days=30)
REFRESH_THRESHOLD = timedelta(days=1)


def generate_token() -> str:
    """Return a fresh URL-safe random session token (~43 chars, 256 bits)."""
    return secrets.token_urlsafe(32)


async def create_session(
    db: AsyncSession,
    *,
    user_id: int,
    user_agent: str | None = None,
    ip: IPv4Address | IPv6Address | None = None,
) -> Session:
    """Insert a new session row for ``user_id`` and return it."""
    now = datetime.now(tz=UTC)
    session = Session(
        id=generate_token(),
        user_id=user_id,
        created_at=now,
        last_seen_at=now,
        expires_at=now + SESSION_LIFETIME,
        user_agent=user_agent,
        ip_inet=ip,
    )
    db.add(session)
    await db.flush()
    return session


async def get_session_by_token(db: AsyncSession, token: str) -> Session | None:
    """Look up a session by its primary-key token."""
    result = await db.execute(select(Session).where(Session.id == token))
    return result.scalar_one_or_none()


async def touch_session(db: AsyncSession, session: Session) -> None:
    """Refresh ``last_seen_at`` and ``expires_at`` if the session is stale.

    No-op when ``last_seen_at`` is within :data:`REFRESH_THRESHOLD` of now,
    so write traffic is bounded to ~one update per session per day.
    """
    now = datetime.now(tz=UTC)
    if now - session.last_seen_at <= REFRESH_THRESHOLD:
        return
    session.last_seen_at = now
    session.expires_at = now + SESSION_LIFETIME
    await db.flush()


async def delete_session(db: AsyncSession, token: str) -> None:
    """Delete the session row identified by ``token``, if it exists."""
    await db.execute(delete(Session).where(Session.id == token))
    await db.flush()


def is_expired(session: Session) -> bool:
    """Return ``True`` if ``session.expires_at`` is in the past."""
    return session.expires_at < datetime.now(tz=UTC)
