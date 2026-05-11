"""Integration tests for ``POST /api/auth/register``."""

from __future__ import annotations

import os

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.skipif(
    not os.getenv("BRYGGERIET_TEST_DATABASE_URL"),
    reason="set BRYGGERIET_TEST_DATABASE_URL to run integration tests",
)


async def test_register_success(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/register",
        json={
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "correct horse battery staple",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "Ada Lovelace"
    assert payload["email"] == "ada@example.com"
    assert isinstance(payload["id"], int)
    assert "created_at" in payload

    set_cookie = response.headers.get("set-cookie", "")
    assert "bryggeriet_session=" in set_cookie


async def test_register_duplicate_email(client: AsyncClient) -> None:
    body = {
        "name": "Ada Lovelace",
        "email": "dup@example.com",
        "password": "correct horse battery staple",
    }
    first = await client.post("/api/auth/register", json=body)
    assert first.status_code == 200

    second = await client.post("/api/auth/register", json=body)
    assert second.status_code == 400
    assert second.json()["detail"] == "Email already registered"


async def test_register_email_normalized(client: AsyncClient) -> None:
    register = await client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "email": "Alice@Example.COM",
            "password": "correct horse battery staple",
        },
    )
    assert register.status_code == 200
    assert register.json()["email"] == "alice@example.com"

    # New client to drop the registration cookie.
    login = await client.post(
        "/api/auth/login",
        json={
            "email": "alice@example.com",
            "password": "correct horse battery staple",
        },
    )
    assert login.status_code == 200
    assert login.json()["email"] == "alice@example.com"
