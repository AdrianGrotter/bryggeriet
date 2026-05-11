"""Integration tests for the ``/api/recipes`` endpoints."""

from __future__ import annotations

import os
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


def _minimal_payload(name: str = "My Recipe") -> dict[str, Any]:
    return {"name": name}


def _full_payload() -> dict[str, Any]:
    return {
        "name": "Full Recipe",
        "target_og": "1.050",
        "target_fg": "1.010",
        "target_abv": "5.20",
        "target_ibu": "35.0",
        "target_ebc": "12.0",
        "boil_time_min": 60,
        "target_volume_l": "20.00",
        "carb_co2_volumes": "2.40",
        "carb_time_days": 14,
        "carb_pressure_bar": "1.20",
        "carb_temperature_c": "4.0",
        "priming_sugar_type": "dextrose",
        "priming_sugar_g": "120.0",
        "notes": "Test recipe with everything.",
        "grains": [
            {"name": "Pilsner malt", "amount_g": "4000.0", "ebc": "3.5"},
            {"name": "Munich malt", "amount_g": "500.0", "ebc": "20.0"},
        ],
        "yeasts": [
            {"name": "US-05", "amount_g": "11.50"},
        ],
        "hops": [
            {
                "name": "Magnum",
                "amount_g": "20.00",
                "alpha_acid_pct": "12.50",
                "duration_min": 60,
                "is_dry_hop": False,
                "is_fwh": True,
            },
            {
                "name": "Citra",
                "amount_g": "30.00",
                "alpha_acid_pct": "13.00",
                "duration_min": 10,
                "is_dry_hop": False,
                "is_fwh": False,
            },
            {
                "name": "Citra (dry hop)",
                "amount_g": "50.00",
                "alpha_acid_pct": "13.00",
                "duration_min": 0,
                "is_dry_hop": True,
                "is_fwh": False,
            },
        ],
        "additionals": [
            {"name": "Whirlfloc", "amount_g": "1.0", "duration_min": 15},
        ],
        "mashings": [
            {"duration_min": 60, "temperature_c": "66.0"},
        ],
        "fermentations": [
            {"duration_days": 14, "temperature_c": "20.0"},
        ],
    }


async def test_create_recipe_minimal(client: AsyncClient) -> None:
    await _register(client, "minimal@example.com")

    response = await client.post("/api/recipes", json=_minimal_payload("Minimal"))
    assert response.status_code == 201, response.text

    payload = response.json()
    assert payload["name"] == "Minimal"
    assert isinstance(payload["id"], int)
    assert isinstance(payload["owner_id"], int)
    assert payload["grains"] == []
    assert payload["yeasts"] == []
    assert payload["hops"] == []
    assert payload["additionals"] == []
    assert payload["mashings"] == []
    assert payload["fermentations"] == []
    assert "created_at" in payload
    assert "updated_at" in payload


async def test_create_recipe_with_children(client: AsyncClient) -> None:
    await _register(client, "full@example.com")

    body = _full_payload()
    response = await client.post("/api/recipes", json=body)
    assert response.status_code == 201, response.text
    payload = response.json()

    assert payload["name"] == "Full Recipe"
    assert payload["boil_time_min"] == 60
    assert payload["priming_sugar_type"] == "dextrose"
    assert payload["notes"] == "Test recipe with everything."

    assert len(payload["grains"]) == 2
    assert [g["position"] for g in payload["grains"]] == [1, 2]
    assert payload["grains"][0]["name"] == "Pilsner malt"
    assert payload["grains"][1]["name"] == "Munich malt"

    assert len(payload["yeasts"]) == 1
    assert payload["yeasts"][0]["position"] == 1
    assert payload["yeasts"][0]["name"] == "US-05"

    assert len(payload["hops"]) == 3
    assert [h["position"] for h in payload["hops"]] == [1, 2, 3]
    assert payload["hops"][0]["is_fwh"] is True
    assert payload["hops"][0]["is_dry_hop"] is False
    assert payload["hops"][2]["is_dry_hop"] is True
    assert payload["hops"][2]["is_fwh"] is False

    assert len(payload["additionals"]) == 1
    assert payload["additionals"][0]["position"] == 1
    assert payload["additionals"][0]["duration_min"] == 15

    assert len(payload["mashings"]) == 1
    assert payload["mashings"][0]["position"] == 1
    assert payload["mashings"][0]["duration_min"] == 60

    assert len(payload["fermentations"]) == 1
    assert payload["fermentations"][0]["position"] == 1
    assert payload["fermentations"][0]["duration_days"] == 14

    # Every child row has its own id.
    for key in ("grains", "yeasts", "hops", "additionals", "mashings", "fermentations"):
        for child in payload[key]:
            assert isinstance(child["id"], int)


async def test_list_recipes_shows_all_users_recipes(client: AsyncClient) -> None:
    # User A
    await _register(client, "alice@example.com", name="Alice")
    a1 = await client.post("/api/recipes", json=_minimal_payload("A-One"))
    a2 = await client.post("/api/recipes", json=_minimal_payload("A-Two"))
    assert a1.status_code == 201
    assert a2.status_code == 201

    list_a = await client.get("/api/recipes")
    assert list_a.status_code == 200
    a_payload = list_a.json()
    a_names = sorted(item["name"] for item in a_payload)
    assert a_names == ["A-One", "A-Two"]
    # owner_name is present on every summary.
    for item in a_payload:
        assert item["owner_name"] == "Alice"

    # User B in a fresh client (no cookie carry-over).
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as bob_client:
        await _register(bob_client, "bob@example.com", name="Bob")
        b1 = await bob_client.post("/api/recipes", json=_minimal_payload("B-One"))
        assert b1.status_code == 201

        # B sees BOTH A's and B's recipes, sorted newest-first.
        list_b = await bob_client.get("/api/recipes")
        assert list_b.status_code == 200
        b_payload = list_b.json()
        b_names = [item["name"] for item in b_payload]
        assert sorted(b_names) == ["A-One", "A-Two", "B-One"]
        # B-One was created last, so it floats to the top.
        assert b_names[0] == "B-One"

        owner_by_name = {item["name"]: item["owner_name"] for item in b_payload}
        assert owner_by_name == {
            "A-One": "Alice",
            "A-Two": "Alice",
            "B-One": "Bob",
        }

    # A's listing now ALSO includes B-One — the list is shared.
    list_a_again = await client.get("/api/recipes")
    assert list_a_again.status_code == 200
    a_names_again = sorted(item["name"] for item in list_a_again.json())
    assert a_names_again == ["A-One", "A-Two", "B-One"]


async def test_get_recipe_other_owners_recipe_is_readable(
    client: AsyncClient,
) -> None:
    await _register(client, "owner@example.com", name="Alice")
    created = await client.post("/api/recipes", json=_minimal_payload("Shared"))
    assert created.status_code == 201
    recipe_id = created.json()["id"]

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as other_client:
        await _register(other_client, "reader@example.com", name="Bob")
        response = await other_client.get(f"/api/recipes/{recipe_id}")
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["id"] == recipe_id
        assert payload["name"] == "Shared"
        assert payload["owner_name"] == "Alice"


async def test_put_recipe_replaces_children(client: AsyncClient) -> None:
    await _register(client, "put@example.com")

    create_body = {
        "name": "Replace Me",
        "grains": [
            {"name": "Grain A", "amount_g": "1000.0"},
            {"name": "Grain B", "amount_g": "2000.0"},
            {"name": "Grain C", "amount_g": "3000.0"},
        ],
    }
    created = await client.post("/api/recipes", json=create_body)
    assert created.status_code == 201
    recipe_id = created.json()["id"]
    assert len(created.json()["grains"]) == 3

    put_body = {
        "name": "Replaced",
        "grains": [
            {"name": "Solo Grain", "amount_g": "5000.0", "ebc": "5.0"},
        ],
    }
    put_response = await client.put(f"/api/recipes/{recipe_id}", json=put_body)
    assert put_response.status_code == 200, put_response.text
    put_payload = put_response.json()
    assert put_payload["name"] == "Replaced"
    assert len(put_payload["grains"]) == 1
    assert put_payload["grains"][0]["position"] == 1
    assert put_payload["grains"][0]["name"] == "Solo Grain"
    # All other child lists were also cleared.
    assert put_payload["yeasts"] == []
    assert put_payload["hops"] == []

    # GET confirms the persisted state.
    get_response = await client.get(f"/api/recipes/{recipe_id}")
    assert get_response.status_code == 200
    get_payload = get_response.json()
    assert len(get_payload["grains"]) == 1
    assert get_payload["grains"][0]["name"] == "Solo Grain"


async def test_delete_recipe_cascades(client: AsyncClient) -> None:
    await _register(client, "delete@example.com")

    body = _full_payload()
    created = await client.post("/api/recipes", json=body)
    assert created.status_code == 201
    recipe_id = created.json()["id"]

    delete_response = await client.delete(f"/api/recipes/{recipe_id}")
    assert delete_response.status_code == 204
    assert delete_response.content == b""

    get_response = await client.get(f"/api/recipes/{recipe_id}")
    assert get_response.status_code == 404


async def test_delete_recipe_not_owned(client: AsyncClient) -> None:
    await _register(client, "owner2@example.com")
    created = await client.post("/api/recipes", json=_minimal_payload("Owned"))
    assert created.status_code == 201
    recipe_id = created.json()["id"]

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as other_client:
        await _register(other_client, "intruder2@example.com")
        response = await other_client.delete(f"/api/recipes/{recipe_id}")
        assert response.status_code == 403
        assert response.json()["detail"] == "You can only edit your own recipes"

    # Original owner can still see the recipe.
    still_there = await client.get(f"/api/recipes/{recipe_id}")
    assert still_there.status_code == 200


async def test_put_recipe_not_owned_403(client: AsyncClient) -> None:
    await _register(client, "put-owner@example.com", name="Alice")
    created = await client.post("/api/recipes", json=_minimal_payload("Alice's"))
    assert created.status_code == 201
    recipe_id = created.json()["id"]

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as other_client:
        await _register(other_client, "put-intruder@example.com", name="Bob")
        response = await other_client.put(
            f"/api/recipes/{recipe_id}",
            json={"name": "Hijacked"},
        )
        assert response.status_code == 403
        assert response.json()["detail"] == "You can only edit your own recipes"

    # The recipe is unchanged.
    still_there = await client.get(f"/api/recipes/{recipe_id}")
    assert still_there.status_code == 200
    assert still_there.json()["name"] == "Alice's"


async def test_unauthenticated_returns_401(client: AsyncClient) -> None:
    # The fixture-supplied client has no session cookie at this point.
    endpoints = [
        ("GET", "/api/recipes"),
        ("POST", "/api/recipes"),
        ("GET", "/api/recipes/1"),
        ("PUT", "/api/recipes/1"),
        ("DELETE", "/api/recipes/1"),
    ]
    for method, url in endpoints:
        if method in {"POST", "PUT"}:
            response = await client.request(method, url, json={"name": "x"})
        else:
            response = await client.request(method, url)
        assert response.status_code == 401, (method, url, response.text)
        assert response.json()["detail"] == "Not authenticated"
