"""Integration tests for ``GET /api/auth/me``."""

from __future__ import annotations

import os

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.skipif(
    not os.getenv("BRYGGERIET_TEST_DATABASE_URL"),
    reason="set BRYGGERIET_TEST_DATABASE_URL to run integration tests",
)


_PASSWORD = "correct horse battery staple"


async def test_me_authenticated(client: AsyncClient) -> None:
    register = await client.post(
        "/api/auth/register",
        json={"name": "Me", "email": "me@example.com", "password": _PASSWORD},
    )
    assert register.status_code == 200
    user_id = register.json()["id"]

    response = await client.get("/api/auth/me")
    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == user_id
    assert payload["email"] == "me@example.com"
    assert payload["name"] == "Me"


async def test_me_unauthenticated(client: AsyncClient) -> None:
    response = await client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"
