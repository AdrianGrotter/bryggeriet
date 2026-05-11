"""Integration tests for the ``/api/brews`` endpoints."""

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
    """Register a user and return their id. Leaves the session cookie set."""
    response = await client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": _PASSWORD},
    )
    assert response.status_code == 200, response.text
    user_id = response.json()["id"]
    assert isinstance(user_id, int)
    return user_id


async def _create_recipe(
    client: AsyncClient, name: str = "Test Recipe"
) -> dict[str, Any]:
    """Create a recipe via the API and return the response payload."""
    response = await client.post("/api/recipes", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


async def _create_brew(
    client: AsyncClient,
    recipe_id: int,
    name: str = "Test Brew",
    status_value: str | None = None,
) -> dict[str, Any]:
    """POST a brew and assert success. Returns the response payload."""
    body: dict[str, Any] = {"recipe_id": recipe_id, "name": name}
    if status_value is not None:
        body["status"] = status_value
    response = await client.post("/api/brews", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_brew_from_owned_recipe(client: AsyncClient) -> None:
    await _register(client, "brewer@example.com")
    recipe = await _create_recipe(client, name="House IPA")

    response = await client.post(
        "/api/brews",
        json={"recipe_id": recipe["id"], "name": "Batch 1"},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["name"] == "Batch 1"
    assert payload["recipe_id"] == recipe["id"]
    assert payload["status"] == "planned"
    assert payload["events"] == []
    assert payload["brewed_at"] is None
    assert payload["completed_at"] is None
    assert isinstance(payload["id"], int)
    assert isinstance(payload["owner_id"], int)
    assert "created_at" in payload
    assert "updated_at" in payload


async def test_create_brew_from_any_recipe_succeeds(client: AsyncClient) -> None:
    # User A owns the recipe.
    await _register(client, "alice2@example.com", name="Alice")
    recipe = await _create_recipe(client, name="Alice's Recipe")
    alice_id = recipe["owner_id"]

    # User B brews it — the brew is owned by B, the recipe stays Alice's.
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as bob:
        bob_id = await _register(bob, "bob2@example.com", name="Bob")
        response = await bob.post(
            "/api/brews",
            json={"recipe_id": recipe["id"], "name": "Shared Batch"},
        )
        assert response.status_code == 201, response.text
        payload = response.json()
        assert payload["name"] == "Shared Batch"
        assert payload["recipe_id"] == recipe["id"]
        assert payload["owner_id"] == bob_id
        assert payload["owner_id"] != alice_id
        assert payload["owner_name"] == "Bob"


async def test_list_brews_shows_all_users_brews(client: AsyncClient) -> None:
    await _register(client, "list-a@example.com", name="Alice")
    recipe_a = await _create_recipe(client, name="A Recipe")
    await _create_brew(client, recipe_a["id"], name="A-Brew-1")
    await _create_brew(client, recipe_a["id"], name="A-Brew-2")

    list_a = await client.get("/api/brews")
    assert list_a.status_code == 200
    a_payload = list_a.json()
    a_names = sorted(item["name"] for item in a_payload)
    assert a_names == ["A-Brew-1", "A-Brew-2"]
    # Each summary carries the joined recipe + owner name.
    for item in a_payload:
        assert item["recipe_name"] == "A Recipe"
        assert item["owner_name"] == "Alice"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as bob:
        await _register(bob, "list-b@example.com", name="Bob")
        recipe_b = await _create_recipe(bob, name="B Recipe")
        await _create_brew(bob, recipe_b["id"], name="B-Brew-1")

        # Bob sees all three brews.
        list_b = await bob.get("/api/brews")
        assert list_b.status_code == 200
        b_payload = list_b.json()
        b_names = sorted(item["name"] for item in b_payload)
        assert b_names == ["A-Brew-1", "A-Brew-2", "B-Brew-1"]

        owner_by_name = {item["name"]: item["owner_name"] for item in b_payload}
        assert owner_by_name == {
            "A-Brew-1": "Alice",
            "A-Brew-2": "Alice",
            "B-Brew-1": "Bob",
        }

    # Alice's list now also includes Bob's brew.
    list_a_again = await client.get("/api/brews")
    assert list_a_again.status_code == 200
    a_names_again = sorted(item["name"] for item in list_a_again.json())
    assert a_names_again == ["A-Brew-1", "A-Brew-2", "B-Brew-1"]


async def test_patch_brew_not_owned_403(client: AsyncClient) -> None:
    await _register(client, "patch-owner@example.com", name="Alice")
    recipe = await _create_recipe(client, name="Alice's Recipe")
    brew = await _create_brew(client, recipe["id"], name="Alice Brew")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as bob:
        await _register(bob, "patch-intruder@example.com", name="Bob")
        response = await bob.patch(
            f"/api/brews/{brew['id']}", json={"name": "Hijacked"}
        )
        assert response.status_code == 403
        assert response.json()["detail"] == "You can only edit your own brews"

    # Alice's brew is unchanged.
    still_there = await client.get(f"/api/brews/{brew['id']}")
    assert still_there.status_code == 200
    assert still_there.json()["name"] == "Alice Brew"


async def test_delete_brew_not_owned_403(client: AsyncClient) -> None:
    await _register(client, "del-owner@example.com", name="Alice")
    recipe = await _create_recipe(client, name="Alice's Recipe")
    brew = await _create_brew(client, recipe["id"], name="Alice Brew")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as bob:
        await _register(bob, "del-intruder@example.com", name="Bob")
        response = await bob.delete(f"/api/brews/{brew['id']}")
        assert response.status_code == 403
        assert response.json()["detail"] == "You can only edit your own brews"

    # Alice's brew is still there.
    still_there = await client.get(f"/api/brews/{brew['id']}")
    assert still_there.status_code == 200


async def test_brewed_at_set_on_brewing_transition(client: AsyncClient) -> None:
    await _register(client, "brew-time@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])
    assert brew["brewed_at"] is None

    before = datetime.now(timezone.utc)
    response = await client.patch(
        f"/api/brews/{brew['id']}", json={"status": "brewing"}
    )
    after = datetime.now(timezone.utc)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] == "brewing"
    assert payload["brewed_at"] is not None

    brewed_at = datetime.fromisoformat(payload["brewed_at"])
    # The stamp must fall within the request window.
    assert before <= brewed_at <= after


async def test_completed_at_set_on_completed_transition(client: AsyncClient) -> None:
    await _register(client, "complete@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])
    brew_id = brew["id"]

    for new_status in ("brewing", "fermenting", "completed"):
        response = await client.patch(
            f"/api/brews/{brew_id}", json={"status": new_status}
        )
        assert response.status_code == 200, (new_status, response.text)

    final = response.json()
    assert final["status"] == "completed"
    assert final["completed_at"] is not None
    assert final["brewed_at"] is not None


async def test_invalid_transition_400(client: AsyncClient) -> None:
    await _register(client, "bad-transition@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])

    response = await client.patch(
        f"/api/brews/{brew['id']}", json={"status": "fermenting"}
    )
    assert response.status_code == 400, response.text
    assert (
        response.json()["detail"] == "Invalid transition from planned to fermenting"
    )


async def test_terminal_completed_no_further_transitions(
    client: AsyncClient,
) -> None:
    await _register(client, "terminal@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])
    brew_id = brew["id"]

    for new_status in ("brewing", "fermenting", "completed"):
        response = await client.patch(
            f"/api/brews/{brew_id}", json={"status": new_status}
        )
        assert response.status_code == 200, (new_status, response.text)

    # Any further transition from completed must fail.
    for next_status in (
        "planned",
        "brewing",
        "fermenting",
        "conditioning",
        "abandoned",
    ):
        response = await client.patch(
            f"/api/brews/{brew_id}", json={"status": next_status}
        )
        assert response.status_code == 400, (next_status, response.text)
        assert response.json()["detail"] == (
            f"Invalid transition from completed to {next_status}"
        )


async def test_patch_partial_actuals(client: AsyncClient) -> None:
    await _register(client, "partial@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])
    brew_id = brew["id"]

    response = await client.patch(
        f"/api/brews/{brew_id}",
        json={"actual_og": "1.050", "actual_fg": "1.010"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["actual_og"] == "1.050"
    assert payload["actual_fg"] == "1.010"
    # Other actuals were not sent, so they stay None.
    assert payload["actual_abv"] is None
    assert payload["actual_ibu"] is None
    assert payload["actual_ebc"] is None
    assert payload["actual_volume_l"] is None
    # And the name + status are unchanged.
    assert payload["name"] == brew["name"]
    assert payload["status"] == "planned"


async def test_delete_brew_cascades_events(client: AsyncClient) -> None:
    await _register(client, "delete-brew@example.com")
    recipe = await _create_recipe(client)
    brew = await _create_brew(client, recipe["id"])
    brew_id = brew["id"]

    for note in ("first", "second"):
        response = await client.post(
            f"/api/brews/{brew_id}/events",
            json={"kind": "note", "note": note},
        )
        assert response.status_code == 201, response.text

    # Sanity check: two events on the brew.
    get_response = await client.get(f"/api/brews/{brew_id}")
    assert get_response.status_code == 200
    assert len(get_response.json()["events"]) == 2

    delete_response = await client.delete(f"/api/brews/{brew_id}")
    assert delete_response.status_code == 204
    assert delete_response.content == b""

    follow_up = await client.get(f"/api/brews/{brew_id}")
    assert follow_up.status_code == 404
