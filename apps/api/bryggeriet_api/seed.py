"""Seed the local database with two users, two recipes, and a brew.

Idempotent: if the marker user already exists, exits 0 without touching the
database. Intended for local development only — invoked from the Aspire
AppHost's `seed` resource. Production never runs this script.

Run manually:

    uv run python -m bryggeriet_api.seed
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bryggeriet_api.auth.passwords import hash_password
from bryggeriet_api.db import AsyncSessionLocal
from bryggeriet_api.models import (
    Brew,
    BrewEvent,
    Recipe,
    RecipeFermentation,
    RecipeGrain,
    RecipeHop,
    RecipeMashing,
    RecipeYeast,
    User,
)

MARKER_EMAIL = "adrian@bryggeriet.local"
SEED_PASSWORD = "bryggeriet"  # noqa: S105 — dev-only fixture password


async def _seed(db: AsyncSession) -> None:
    existing = await db.execute(select(User).where(User.email == MARKER_EMAIL))
    if existing.scalar_one_or_none() is not None:
        print(f"seed: marker user {MARKER_EMAIL} already present — skipping")
        return

    hashed_pw = hash_password(SEED_PASSWORD)
    adrian = User(name="Adrian", email=MARKER_EMAIL, password_hash=hashed_pw)
    sven = User(name="Sven", email="sven@bryggeriet.local", password_hash=hashed_pw)
    db.add_all([adrian, sven])
    await db.flush()

    ipa = Recipe(
        owner_id=adrian.id,
        name="House IPA",
        target_og=Decimal("1.058"),
        target_fg=Decimal("1.012"),
        target_abv=Decimal("6.00"),
        target_ibu=Decimal("55.0"),
        target_ebc=Decimal("12.0"),
        target_volume_l=Decimal("20.00"),
        boil_time_min=60,
        carb_co2_volumes=Decimal("2.40"),
        carb_temperature_c=Decimal("4.0"),
        notes="A solid every-day IPA. Citra forward, with Mosaic backing.",
    )
    db.add(ipa)
    await db.flush()

    db.add_all([
        RecipeGrain(
            recipe_id=ipa.id,
            name="Pilsner Malt",
            amount_g=Decimal("4500.0"),
            ebc=Decimal("3.0"),
            position=1,
        ),
        RecipeGrain(
            recipe_id=ipa.id,
            name="Crystal 60L",
            amount_g=Decimal("300.0"),
            ebc=Decimal("120.0"),
            position=2,
        ),
        RecipeYeast(
            recipe_id=ipa.id,
            name="Lallemand Verdant IPA",
            amount_g=Decimal("11.00"),
            position=1,
        ),
        RecipeHop(
            recipe_id=ipa.id,
            name="Citra",
            amount_g=Decimal("30.00"),
            alpha_acid_pct=Decimal("12.50"),
            duration_min=60,
            is_dry_hop=False,
            is_fwh=False,
            position=1,
        ),
        RecipeHop(
            recipe_id=ipa.id,
            name="Mosaic",
            amount_g=Decimal("30.00"),
            alpha_acid_pct=Decimal("11.50"),
            duration_min=15,
            is_dry_hop=False,
            is_fwh=False,
            position=2,
        ),
        RecipeHop(
            recipe_id=ipa.id,
            name="Citra (dry hop)",
            amount_g=Decimal("50.00"),
            alpha_acid_pct=Decimal("12.50"),
            duration_min=0,
            is_dry_hop=True,
            is_fwh=False,
            position=3,
        ),
        RecipeMashing(
            recipe_id=ipa.id,
            duration_min=60,
            temperature_c=Decimal("66.0"),
            position=1,
        ),
        RecipeFermentation(
            recipe_id=ipa.id,
            duration_days=14,
            temperature_c=Decimal("19.0"),
            position=1,
        ),
    ])

    saison = Recipe(
        owner_id=sven.id,
        name="Belgian Saison",
        target_og=Decimal("1.052"),
        target_fg=Decimal("1.006"),
        target_abv=Decimal("6.00"),
        target_ibu=Decimal("28.0"),
        target_ebc=Decimal("7.0"),
        target_volume_l=Decimal("20.00"),
        boil_time_min=60,
        notes="Dry, peppery, classic farmhouse character.",
    )
    db.add(saison)
    await db.flush()

    db.add_all([
        RecipeGrain(
            recipe_id=saison.id,
            name="Pilsner Malt",
            amount_g=Decimal("4200.0"),
            ebc=Decimal("3.0"),
            position=1,
        ),
        RecipeGrain(
            recipe_id=saison.id,
            name="Wheat Malt",
            amount_g=Decimal("500.0"),
            ebc=Decimal("4.0"),
            position=2,
        ),
        RecipeYeast(
            recipe_id=saison.id,
            name="Wyeast 3711 French Saison",
            amount_g=Decimal("125.00"),
            position=1,
        ),
        RecipeHop(
            recipe_id=saison.id,
            name="Saaz",
            amount_g=Decimal("40.00"),
            alpha_acid_pct=Decimal("3.50"),
            duration_min=60,
            is_dry_hop=False,
            is_fwh=False,
            position=1,
        ),
        RecipeMashing(
            recipe_id=saison.id,
            duration_min=60,
            temperature_c=Decimal("64.0"),
            position=1,
        ),
        RecipeFermentation(
            recipe_id=saison.id,
            duration_days=21,
            temperature_c=Decimal("24.0"),
            position=1,
        ),
    ])

    now = datetime.now(tz=UTC)
    brew = Brew(
        owner_id=adrian.id,
        recipe_id=ipa.id,
        name="House IPA — Batch #1",
        status="fermenting",
        actual_og=Decimal("1.059"),
        brewed_at=now - timedelta(days=5),
        notes="Mash temp hit 67°C, slightly higher than target.",
    )
    db.add(brew)
    await db.flush()

    db.add_all([
        BrewEvent(
            brew_id=brew.id,
            kind="gravity_reading",
            occurred_at=now - timedelta(days=5),
            note="Pre-fermentation OG.",
            payload={"sg": "1.059"},
        ),
        BrewEvent(
            brew_id=brew.id,
            kind="temperature_reading",
            occurred_at=now - timedelta(days=4),
            note="Fermentation chamber holding steady.",
            payload={"temperature_c": "19.0"},
        ),
        BrewEvent(
            brew_id=brew.id,
            kind="gravity_reading",
            occurred_at=now - timedelta(days=2),
            note="Day-3 gravity check.",
            payload={"sg": "1.020"},
        ),
    ])

    await db.commit()
    print(
        f"seed: created users {adrian.email} / {sven.email}, "
        "2 recipes, 1 brew with 3 events. "
        f"Log in with password '{SEED_PASSWORD}'."
    )


async def main() -> None:
    async with AsyncSessionLocal() as session:
        await _seed(session)


if __name__ == "__main__":
    asyncio.run(main())
