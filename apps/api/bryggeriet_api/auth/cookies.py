"""Cookie helpers for the session cookie."""

from __future__ import annotations

from fastapi import Response

from bryggeriet_api.auth.sessions import SESSION_LIFETIME

COOKIE_NAME = "bryggeriet_session"


def set_session_cookie(response: Response, token: str, *, environment: str) -> None:
    """Set the session cookie on ``response``.

    ``Secure`` is enabled for every environment except ``"local"``. The
    caller supplies ``environment`` so this helper stays free of any
    direct dependency on :mod:`bryggeriet_api.settings`.
    """
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        secure=environment != "local",
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    """Clear the session cookie via ``Set-Cookie: <name>=; Max-Age=0``."""
    response.delete_cookie(COOKIE_NAME, path="/")
