"""Integration tests for ``POST /api/auth/login``."""

from __future__ import annotations

import os

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.skipif(
    not os.getenv("BRYGGERIET_TEST_DATABASE_URL"),
    reason="set BRYGGERIET_TEST_DATABASE_URL to run integration tests",
)


_PASSWORD = "correct horse battery staple"


async def _register(client: AsyncClient, email: str = "user@example.com") -> None:
    response = await client.post(
        "/api/auth/register",
        json={"name": "User", "email": email, "password": _PASSWORD},
    )
    assert response.status_code == 200
    # Clear cookie to make subsequent /login responses independent.
    client.cookies.clear()


async def test_login_success(client: AsyncClient) -> None:
    await _register(client)

    response = await client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": _PASSWORD},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["email"] == "user@example.com"
    assert "bryggeriet_session=" in response.headers.get("set-cookie", "")


async def test_login_invalid_password(client: AsyncClient) -> None:
    await _register(client)

    response = await client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


async def test_login_unknown_email(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/login",
        json={"email": "noone@example.com", "password": _PASSWORD},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"
