"""FastAPI router for the ``/api/brews/*`` endpoints.

Brews are top-level resources owned by a user. Events live as a sub-resource
under each brew. Reads are open to any authenticated user (this is a closed
friend-group app); writes are restricted to the brew's owner.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from bryggeriet_api.auth.dependencies import get_current_user, require_owner
from bryggeriet_api.brews.transitions import assert_transition
from bryggeriet_api.db import get_session
from bryggeriet_api.models import Brew, BrewEvent, Recipe, User
from bryggeriet_api.schemas.brew import (
    BrewCreate,
    BrewEventCreate,
    BrewEventRead,
    BrewEventUpdate,
    BrewRead,
    BrewSummary,
    BrewUpdate,
)

router = APIRouter(prefix="/api/brews", tags=["brews"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    """Return a timezone-aware UTC ``datetime`` for `brewed_at`/`completed_at`."""
    return datetime.now(timezone.utc)


async def _get_brew(db: AsyncSession, brew_id: int) -> Brew | None:
    """Fetch a brew by id (without eager-loading any relationships)."""
    result = await db.execute(select(Brew).where(Brew.id == brew_id))
    return result.scalar_one_or_none()


async def _get_brew_with_owner_and_events(
    db: AsyncSession, brew_id: int
) -> Brew | None:
    """Fetch a brew with ``owner``, ``recipe``, and ``events`` eager-loaded."""
    result = await db.execute(
        select(Brew)
        .where(Brew.id == brew_id)
        .options(
            selectinload(Brew.owner),
            selectinload(Brew.recipe),
            selectinload(Brew.events),
        )
    )
    return result.scalar_one_or_none()


async def _recipe_exists(db: AsyncSession, recipe_id: int) -> bool:
    """Return ``True`` if a recipe with ``recipe_id`` exists (any owner)."""
    result = await db.execute(select(Recipe.id).where(Recipe.id == recipe_id))
    return result.scalar_one_or_none() is not None


def _serialize_brew(brew: Brew) -> BrewRead:
    """Build a ``BrewRead`` from a fully-loaded brew (owner + events)."""
    return BrewRead.model_validate(
        {
            "id": brew.id,
            "owner_id": brew.owner_id,
            "owner_name": brew.owner.name,
            "recipe_id": brew.recipe_id,
            "name": brew.name,
            "status": brew.status,
            "actual_og": brew.actual_og,
            "actual_fg": brew.actual_fg,
            "actual_abv": brew.actual_abv,
            "actual_ibu": brew.actual_ibu,
            "actual_ebc": brew.actual_ebc,
            "actual_volume_l": brew.actual_volume_l,
            "notes": brew.notes,
            "brewed_at": brew.brewed_at,
            "completed_at": brew.completed_at,
            "created_at": brew.created_at,
            "updated_at": brew.updated_at,
            "events": brew.events,
        }
    )


# ---------------------------------------------------------------------------
# Brew endpoints
# ---------------------------------------------------------------------------


@router.get("", response_model=list[BrewSummary])
async def list_brews(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> list[BrewSummary]:
    """List every brew in the system (most-recent first), with owner attribution."""
    result = await db.execute(
        select(Brew)
        .options(selectinload(Brew.owner), selectinload(Brew.recipe))
        .order_by(Brew.created_at.desc(), Brew.id.desc())
    )
    brews = result.scalars().all()
    return [
        BrewSummary(
            id=brew.id,
            name=brew.name,
            owner_name=brew.owner.name,
            status=brew.status,  # type: ignore[arg-type]
            recipe_id=brew.recipe_id,
            recipe_name=brew.recipe.name,
            brewed_at=brew.brewed_at,
            completed_at=brew.completed_at,
            updated_at=brew.updated_at,
        )
        for brew in brews
    ]


@router.post("", response_model=BrewRead, status_code=status.HTTP_201_CREATED)
async def create_brew(
    body: BrewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> BrewRead:
    """Create a new brew from any existing recipe.

    The new brew is owned by the current user; the source recipe can belong
    to any user (recipes are shared across the friend group).
    """
    if not await _recipe_exists(db, body.recipe_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Recipe not found",
        )

    brew = Brew(
        owner_id=current_user.id,
        recipe_id=body.recipe_id,
        name=body.name,
        status=body.status,
    )
    db.add(brew)
    await db.flush()
    await db.refresh(brew, ["events", "owner"])
    await db.commit()
    return _serialize_brew(brew)


@router.get("/{brew_id}", response_model=BrewRead)
async def get_brew(
    brew_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> BrewRead:
    """Fetch a single brew (with its event timeline), readable by anyone authed."""
    brew = await _get_brew_with_owner_and_events(db, brew_id)
    if brew is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brew not found",
        )
    return _serialize_brew(brew)


@router.patch("/{brew_id}", response_model=BrewRead)
async def update_brew(
    brew_id: int,
    body: BrewUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> BrewRead:
    """Apply a partial update to a brew (owner only), validating status transitions."""
    brew = await _get_brew_with_owner_and_events(db, brew_id)
    if brew is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brew not found",
        )
    require_owner(brew, current_user, resource_name="brew")

    # Only the fields the client actually sent get applied; unsent fields
    # are not overwritten with None.
    updates = body.model_dump(exclude_unset=True)

    new_status = updates.pop("status", None)
    if new_status is not None:
        assert_transition(brew.status, new_status)
        old_status = brew.status
        brew.status = new_status

        # Side effects on entering a particular state. We respect any
        # explicit timestamp the client also sent in the same PATCH;
        # only auto-fill when the column is currently null AND the client
        # didn't set it themselves.
        if (
            new_status == "brewing"
            and old_status != "brewing"
            and brew.brewed_at is None
            and "brewed_at" not in updates
        ):
            brew.brewed_at = _now()
        if (
            new_status == "completed"
            and old_status != "completed"
            and brew.completed_at is None
            and "completed_at" not in updates
        ):
            brew.completed_at = _now()

    for field, value in updates.items():
        setattr(brew, field, value)

    await db.flush()
    await db.refresh(brew, ["events"])
    await db.commit()
    return _serialize_brew(brew)


@router.delete("/{brew_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_brew(
    brew_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> Response:
    """Delete a brew (owner only). Cascades to all its events."""
    brew = await _get_brew(db, brew_id)
    if brew is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brew not found",
        )
    require_owner(brew, current_user, resource_name="brew")
    await db.delete(brew)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Brew event sub-resource
# ---------------------------------------------------------------------------


async def _load_brew_for_event_write(
    db: AsyncSession, brew_id: int, current_user: User
) -> Brew:
    """Load a brew and enforce existence-404 + owner-403 for event mutations."""
    brew = await _get_brew(db, brew_id)
    if brew is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brew not found",
        )
    require_owner(brew, current_user, resource_name="brew")
    return brew


async def _get_event(
    db: AsyncSession, brew_id: int, event_id: int
) -> BrewEvent | None:
    """Fetch an event scoped to its parent brew, ignoring ownership."""
    result = await db.execute(
        select(BrewEvent).where(
            BrewEvent.id == event_id,
            BrewEvent.brew_id == brew_id,
        )
    )
    return result.scalar_one_or_none()


@router.post(
    "/{brew_id}/events",
    response_model=BrewEventRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_brew_event(
    brew_id: int,
    body: BrewEventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> BrewEventRead:
    """Append an event to a brew's timeline (owner only)."""
    brew = await _load_brew_for_event_write(db, brew_id, current_user)

    event = BrewEvent(
        brew_id=brew.id,
        kind=body.kind,
        occurred_at=body.occurred_at or _now(),
        note=body.note,
        payload=body.payload,
    )
    db.add(event)
    await db.flush()
    await db.refresh(event)
    await db.commit()
    return BrewEventRead.model_validate(event)


@router.patch(
    "/{brew_id}/events/{event_id}",
    response_model=BrewEventRead,
)
async def update_brew_event(
    brew_id: int,
    event_id: int,
    body: BrewEventUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> BrewEventRead:
    """Apply a partial update to a single event (owner of the parent brew only)."""
    await _load_brew_for_event_write(db, brew_id, current_user)

    event = await _get_event(db, brew_id, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    updates = body.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(event, field, value)

    await db.flush()
    await db.refresh(event)
    await db.commit()
    return BrewEventRead.model_validate(event)


@router.delete(
    "/{brew_id}/events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_brew_event(
    brew_id: int,
    event_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> Response:
    """Delete a single event from a brew's timeline (owner of the parent brew only)."""
    await _load_brew_for_event_write(db, brew_id, current_user)

    event = await _get_event(db, brew_id, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )
    await db.delete(event)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
