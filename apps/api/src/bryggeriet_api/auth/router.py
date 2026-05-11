"""FastAPI router for the ``/api/auth/*`` endpoints."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv6Address, ip_address

from argon2 import PasswordHasher
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bryggeriet_api.auth.cookies import (
    COOKIE_NAME,
    clear_session_cookie,
    set_session_cookie,
)
from bryggeriet_api.auth.dependencies import get_current_user
from bryggeriet_api.auth.passwords import (
    hash_password,
    needs_rehash,
    verify_password,
)
from bryggeriet_api.auth.sessions import create_session, delete_session
from bryggeriet_api.db import get_session
from bryggeriet_api.models import User
from bryggeriet_api.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from bryggeriet_api.settings import get_settings

router = APIRouter(prefix="/api/auth", tags=["auth"])

# A precomputed Argon2 hash used to keep ``/login`` response time uniform
# whether or not the supplied email exists. ``PasswordHasher.verify`` is
# called against this when no user is found to avoid an account-enumeration
# side channel.
_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("dummy")


def _client_ip(request: Request) -> IPv4Address | IPv6Address | None:
    if request.client is None:
        return None
    try:
        return ip_address(request.client.host)
    except ValueError:
        return None


@router.post("/register", response_model=UserResponse)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_session),
) -> UserResponse:
    """Create a user account and start a session."""
    email = body.email.lower()

    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    user = User(
        name=body.name,
        email=email,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    session = await create_session(
        db,
        user_id=user.id,
        user_agent=request.headers.get("user-agent"),
        ip=_client_ip(request),
    )
    await db.commit()

    set_session_cookie(response, session.id, environment=get_settings().environment)
    return UserResponse.model_validate(user)


@router.post("/login", response_model=UserResponse)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_session),
) -> UserResponse:
    """Verify credentials and start a session."""
    email = body.email.lower()

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None:
        # Run verify against a dummy hash to keep timing uniform with the
        # found-user path, regardless of whether the email exists.
        verify_password(_DUMMY_HASH, body.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not verify_password(user.password_hash, body.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
        await db.flush()

    session = await create_session(
        db,
        user_id=user.id,
        user_agent=request.headers.get("user-agent"),
        ip=_client_ip(request),
    )
    await db.commit()

    set_session_cookie(response, session.id, environment=get_settings().environment)
    return UserResponse.model_validate(user)


@router.post("/logout")
async def logout(
    request: Request,
    db: AsyncSession = Depends(get_session),
) -> Response:
    """Delete the current session row (if any) and clear the cookie.

    Idempotent: always returns 204, whether or not a session existed.
    """
    token = request.cookies.get(COOKIE_NAME)
    if token:
        await delete_session(db, token)
        await db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookie(response)
    return response


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the currently authenticated user."""
    return UserResponse.model_validate(current_user)
