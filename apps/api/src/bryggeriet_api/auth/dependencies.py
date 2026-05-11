"""FastAPI dependencies for retrieving the current authenticated user."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bryggeriet_api.auth.cookies import COOKIE_NAME
from bryggeriet_api.auth.sessions import (
    get_session_by_token,
    is_expired,
    touch_session,
)
from bryggeriet_api.db import get_session
from bryggeriet_api.models import User


async def _resolve_user(request: Request, db: AsyncSession) -> User | None:
    """Resolve the current user from the session cookie or return ``None``."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None

    session = await get_session_by_token(db, token)
    if session is None or is_expired(session):
        return None

    await touch_session(db, session)

    result = await db.execute(select(User).where(User.id == session.user_id))
    return result.scalar_one_or_none()


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_session),
) -> User:
    """Return the authenticated user or raise 401."""
    user = await _resolve_user(request, db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return user


async def get_optional_user(
    request: Request,
    db: AsyncSession = Depends(get_session),
) -> User | None:
    """Return the authenticated user if present, otherwise ``None``."""
    return await _resolve_user(request, db)
