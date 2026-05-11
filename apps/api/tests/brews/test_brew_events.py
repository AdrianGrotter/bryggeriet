"""Integration tests for the ``/api/brews/{brew_id}/events`` sub-resource."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from bryggeriet_api.main import app

pytestmark = pytest.mark.skipif(
    not os.getenv("BRYGGERIET_TEST_DATABASE_URL"),
    reason="set BRYGGERIET_TEST_DATABASE_URL to run integration tests",
)


_PASSWORD = "correct horse battery staple"


async def _register(client: AsyncClient, email: str, name: str = "Tester") -> int:
    response = await client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": _PASSWORD},
    )
    assert response.status_code == 200, response.text
    user_id = response.json()["id"]
    assert isinstance(user_id, int)
    return user_id


async def _create_recipe(client: AsyncClient) -> dict[str, Any]:
    response = await client.post("/api/recipes", json={"name": "Event Recipe"})
    assert response.status_code == 201, response.text
    return response.json()


async def _create_brew(client: AsyncClient, recipe_id: int) -> dict[str, Any]:
    response = await client.post(
        "/api/brews",
        json={"recipe_id": recipe_id, "name": "Event Brew"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_post_event_default_occurred_at(client: AsyncClient) -> None:
    await _register(client, "ev-default@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])

    before = datetime.now(timezone.utc)
    response = await client.post(
        f"/api/brews/{brew['id']}/events",
        json={"kind": "note", "note": "Pitched yeast."},
    )
    after = datetime.now(timezone.utc)
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["kind"] == "note"
    assert payload["note"] == "Pitched yeast."
    assert payload["payload"] is None
    assert payload["occurred_at"] is not None
    occurred_at = datetime.fromisoformat(payload["occurred_at"])
    assert before <= occurred_at <= after


async def test_post_gravity_reading_with_payload(client: AsyncClient) -> None:
    """`payload` is opaque JSONB — whatever the client sends round-trips.

    JSON has no native decimal type; clients that want decimal precision
    send strings (``"1.052"``), clients that don't can send numbers. The
    server stores whichever was sent.
    """
    await _register(client, "ev-gravity@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])

    response = await client.post(
        f"/api/brews/{brew['id']}/events",
        json={
            "kind": "gravity_reading",
            "payload": {"sg": "1.052"},
        },
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["kind"] == "gravity_reading"
    assert payload["payload"] == {"sg": "1.052"}


async def test_patch_event(client: AsyncClient) -> None:
    await _register(client, "ev-patch@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])

    create = await client.post(
        f"/api/brews/{brew['id']}/events",
        json={"kind": "note", "note": "original", "payload": {"a": 1}},
    )
    assert create.status_code == 201, create.text
    event_id = create.json()["id"]
    original_occurred_at = create.json()["occurred_at"]

    patch = await client.patch(
        f"/api/brews/{brew['id']}/events/{event_id}",
        json={"note": "updated", "payload": {"b": 2}},
    )
    assert patch.status_code == 200, patch.text
    payload = patch.json()
    assert payload["note"] == "updated"
    assert payload["payload"] == {"b": 2}
    # Fields not sent in the PATCH stay where they were.
    assert payload["kind"] == "note"
    assert payload["occurred_at"] == original_occurred_at


async def test_delete_event(client: AsyncClient) -> None:
    await _register(client, "ev-delete@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])

    create = await client.post(
        f"/api/brews/{brew['id']}/events",
        json={"kind": "note", "note": "to-be-deleted"},
    )
    assert create.status_code == 201, create.text
    event_id = create.json()["id"]

    # Verify it's listed on the brew first.
    pre = await client.get(f"/api/brews/{brew['id']}")
    assert pre.status_code == 200
    assert any(ev["id"] == event_id for ev in pre.json()["events"])

    delete = await client.delete(
        f"/api/brews/{brew['id']}/events/{event_id}"
    )
    assert delete.status_code == 204
    assert delete.content == b""

    post = await client.get(f"/api/brews/{brew['id']}")
    assert post.status_code == 200
    assert post.json()["events"] == []


async def test_post_event_on_unowned_brew_403(client: AsyncClient) -> None:
    # User A owns the brew.
    await _register(client, "ev-owner@example.com", name="Alice")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])

    # User B tries to write an event onto Alice's brew.
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as bob:
        await _register(bob, "ev-intruder@example.com", name="Bob")
        response = await bob.post(
            f"/api/brews/{brew['id']}/events",
            json={"kind": "note", "note": "I am not supposed to be here"},
        )
        assert response.status_code == 403, response.text
        assert response.json()["detail"] == "You can only edit your own brews"


async def test_patch_event_on_unowned_brew_403(client: AsyncClient) -> None:
    # User A owns the brew + an event on it.
    await _register(client, "ev-patch-owner@example.com", name="Alice")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])

    create = await client.post(
        f"/api/brews/{brew['id']}/events",
        json={"kind": "note", "note": "Alice's note"},
    )
    assert create.status_code == 201
    event_id = create.json()["id"]

    # User B tries to PATCH Alice's event.
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as bob:
        await _register(bob, "ev-patch-intruder@example.com", name="Bob")
        response = await bob.patch(
            f"/api/brews/{brew['id']}/events/{event_id}",
            json={"note": "hijacked"},
        )
        assert response.status_code == 403, response.text
        assert response.json()["detail"] == "You can only edit your own brews"

    # The event is unchanged.
    show = await client.get(f"/api/brews/{brew['id']}")
    assert show.status_code == 200
    events = {ev["id"]: ev for ev in show.json()["events"]}
    assert events[event_id]["note"] == "Alice's note"


async def test_delete_event_on_unowned_brew_403(client: AsyncClient) -> None:
    # User A owns the brew + event.
    await _register(client, "ev-del-owner@example.com", name="Alice")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])

    create = await client.post(
        f"/api/brews/{brew['id']}/events",
        json={"kind": "note", "note": "Alice's note"},
    )
    assert create.status_code == 201
    event_id = create.json()["id"]

    # User B tries to DELETE Alice's event.
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as bob:
        await _register(bob, "ev-del-intruder@example.com", name="Bob")
        response = await bob.delete(
            f"/api/brews/{brew['id']}/events/{event_id}"
        )
        assert response.status_code == 403, response.text
        assert response.json()["detail"] == "You can only edit your own brews"

    # The event is still there.
    show = await client.get(f"/api/brews/{brew['id']}")
    assert show.status_code == 200
    assert any(ev["id"] == event_id for ev in show.json()["events"])
