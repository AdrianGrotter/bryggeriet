"""Integration tests for ``POST /api/auth/logout``."""

from __future__ import annotations

import os

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.skipif(
    not os.getenv("BRYGGERIET_TEST_DATABASE_URL"),
    reason="set BRYGGERIET_TEST_DATABASE_URL to run integration tests",
)


_PASSWORD = "correct horse battery staple"


async def test_logout_clears_cookie(client: AsyncClient) -> None:
    register = await client.post(
        "/api/auth/register",
        json={"name": "User", "email": "logout@example.com", "password": _PASSWORD},
    )
    assert register.status_code == 200

    logout = await client.post("/api/auth/logout")
    assert logout.status_code == 204
    set_cookie = logout.headers.get("set-cookie", "")
    assert "bryggeriet_session=" in set_cookie
    assert "Max-Age=0" in set_cookie or "max-age=0" in set_cookie

    # The httpx client retains the cleared cookie value (empty); /me should 401.
    client.cookies.clear()
    me = await client.get("/api/auth/me")
    assert me.status_code == 401


async def test_logout_without_session(client: AsyncClient) -> None:
    response = await client.post("/api/auth/logout")
    assert response.status_code == 204
