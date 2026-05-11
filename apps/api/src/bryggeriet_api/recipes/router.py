"""FastAPI router for the ``/api/recipes/*`` endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from bryggeriet_api.auth.dependencies import get_current_user
from bryggeriet_api.db import get_session
from bryggeriet_api.models import (
    Recipe,
    RecipeAdditional,
    RecipeFermentation,
    RecipeGrain,
    RecipeHop,
    RecipeMashing,
    RecipeYeast,
    User,
)
from bryggeriet_api.schemas.recipe import (
    RecipeRead,
    RecipeSummary,
    RecipeWrite,
)

router = APIRouter(prefix="/api/recipes", tags=["recipes"])


_CHILD_RELATIONSHIPS = (
    "grains",
    "yeasts",
    "hops",
    "additionals",
    "mashings",
    "fermentations",
)


def _apply_scalar_fields(recipe: Recipe, body: RecipeWrite) -> None:
    """Copy the scalar (non-child) fields from ``body`` onto ``recipe``."""
    recipe.name = body.name
    recipe.target_og = body.target_og
    recipe.target_fg = body.target_fg
    recipe.target_abv = body.target_abv
    recipe.target_ibu = body.target_ibu
    recipe.target_ebc = body.target_ebc
    recipe.boil_time_min = body.boil_time_min
    recipe.target_volume_l = body.target_volume_l
    recipe.carb_co2_volumes = body.carb_co2_volumes
    recipe.carb_time_days = body.carb_time_days
    recipe.carb_pressure_bar = body.carb_pressure_bar
    recipe.carb_temperature_c = body.carb_temperature_c
    recipe.priming_sugar_type = body.priming_sugar_type
    recipe.priming_sugar_g = body.priming_sugar_g
    recipe.notes = body.notes


def _build_children(recipe_id: int, body: RecipeWrite) -> list[object]:
    """Construct child ORM rows for ``body`` with positions assigned 1..N."""
    children: list[object] = []
    for position, grain in enumerate(body.grains, start=1):
        children.append(
            RecipeGrain(
                recipe_id=recipe_id,
                name=grain.name,
                amount_g=grain.amount_g,
                ebc=grain.ebc,
                position=position,
            )
        )
    for position, yeast in enumerate(body.yeasts, start=1):
        children.append(
            RecipeYeast(
                recipe_id=recipe_id,
                name=yeast.name,
                amount_g=yeast.amount_g,
                position=position,
            )
        )
    for position, hop in enumerate(body.hops, start=1):
        children.append(
            RecipeHop(
                recipe_id=recipe_id,
                name=hop.name,
                amount_g=hop.amount_g,
                alpha_acid_pct=hop.alpha_acid_pct,
                duration_min=hop.duration_min,
                is_dry_hop=hop.is_dry_hop,
                is_fwh=hop.is_fwh,
                position=position,
            )
        )
    for position, additional in enumerate(body.additionals, start=1):
        children.append(
            RecipeAdditional(
                recipe_id=recipe_id,
                name=additional.name,
                amount_g=additional.amount_g,
                duration_min=additional.duration_min,
                position=position,
            )
        )
    for position, mashing in enumerate(body.mashings, start=1):
        children.append(
            RecipeMashing(
                recipe_id=recipe_id,
                duration_min=mashing.duration_min,
                temperature_c=mashing.temperature_c,
                position=position,
            )
        )
    for position, fermentation in enumerate(body.fermentations, start=1):
        children.append(
            RecipeFermentation(
                recipe_id=recipe_id,
                duration_days=fermentation.duration_days,
                temperature_c=fermentation.temperature_c,
                position=position,
            )
        )
    return children


async def _get_owned_recipe(
    db: AsyncSession, recipe_id: int, owner_id: int
) -> Recipe | None:
    """Return the recipe with ``recipe_id`` if owned by ``owner_id`` else ``None``."""
    result = await db.execute(
        select(Recipe).where(Recipe.id == recipe_id, Recipe.owner_id == owner_id)
    )
    return result.scalar_one_or_none()


async def _refresh_children(db: AsyncSession, recipe: Recipe) -> None:
    """Refresh the recipe's child relationships from the database."""
    await db.refresh(recipe, list(_CHILD_RELATIONSHIPS))


@router.get("", response_model=list[RecipeSummary])
async def list_recipes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> list[RecipeSummary]:
    """List the current user's recipes (summary view, no children inlined)."""
    result = await db.execute(
        select(Recipe)
        .where(Recipe.owner_id == current_user.id)
        .order_by(Recipe.created_at.desc(), Recipe.id.desc())
    )
    recipes = result.scalars().all()
    return [RecipeSummary.model_validate(recipe) for recipe in recipes]


@router.post("", response_model=RecipeRead, status_code=status.HTTP_201_CREATED)
async def create_recipe(
    body: RecipeWrite,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> RecipeRead:
    """Create a new recipe owned by the current user, including any children."""
    recipe = Recipe(owner_id=current_user.id)
    _apply_scalar_fields(recipe, body)
    db.add(recipe)
    await db.flush()

    for child in _build_children(recipe.id, body):
        db.add(child)
    await db.flush()

    await _refresh_children(db, recipe)
    await db.commit()
    return RecipeRead.model_validate(recipe)


@router.get("/{recipe_id}", response_model=RecipeRead)
async def get_recipe(
    recipe_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> RecipeRead:
    """Fetch one recipe (with children) owned by the current user."""
    recipe = await _get_owned_recipe(db, recipe_id, current_user.id)
    if recipe is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found",
        )
    await _refresh_children(db, recipe)
    return RecipeRead.model_validate(recipe)


@router.put("/{recipe_id}", response_model=RecipeRead)
async def replace_recipe(
    recipe_id: int,
    body: RecipeWrite,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> RecipeRead:
    """Atomically replace a recipe and all of its children."""
    recipe = await _get_owned_recipe(db, recipe_id, current_user.id)
    if recipe is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found",
        )

    _apply_scalar_fields(recipe, body)

    # Delete all existing child rows for this recipe; the new ones are
    # inserted below with freshly-assigned positions 1..N.
    await db.execute(
        delete(RecipeGrain).where(RecipeGrain.recipe_id == recipe.id)
    )
    await db.execute(
        delete(RecipeYeast).where(RecipeYeast.recipe_id == recipe.id)
    )
    await db.execute(delete(RecipeHop).where(RecipeHop.recipe_id == recipe.id))
    await db.execute(
        delete(RecipeAdditional).where(RecipeAdditional.recipe_id == recipe.id)
    )
    await db.execute(
        delete(RecipeMashing).where(RecipeMashing.recipe_id == recipe.id)
    )
    await db.execute(
        delete(RecipeFermentation).where(RecipeFermentation.recipe_id == recipe.id)
    )
    await db.flush()

    for child in _build_children(recipe.id, body):
        db.add(child)
    await db.flush()

    await _refresh_children(db, recipe)
    await db.commit()
    return RecipeRead.model_validate(recipe)


@router.delete("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recipe(
    recipe_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> Response:
    """Delete a recipe owned by the current user. Children cascade."""
    recipe = await _get_owned_recipe(db, recipe_id, current_user.id)
    if recipe is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found",
        )
    await db.delete(recipe)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
