"""FastAPI router for the ``/api/brews/*`` endpoints.

Brews are top-level, owner-scoped resources. Events live as a sub-resource
under each brew. All endpoints require an authenticated user and respond with
404 when the brew is not owned by the caller (never leaking existence).
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from bryggeriet_api.auth.dependencies import get_current_user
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


async def _get_owned_brew(
    db: AsyncSession, brew_id: int, owner_id: int
) -> Brew | None:
    """Fetch a brew (with events eager-loaded) only if owned by ``owner_id``."""
    result = await db.execute(
        select(Brew)
        .where(Brew.id == brew_id, Brew.owner_id == owner_id)
        .options(selectinload(Brew.events))
    )
    return result.scalar_one_or_none()


async def _get_owned_event(
    db: AsyncSession, brew_id: int, event_id: int, owner_id: int
) -> BrewEvent | None:
    """Fetch an event only if its parent brew is owned by ``owner_id``."""
    result = await db.execute(
        select(BrewEvent)
        .join(Brew, BrewEvent.brew_id == Brew.id)
        .where(
            BrewEvent.id == event_id,
            BrewEvent.brew_id == brew_id,
            Brew.owner_id == owner_id,
        )
    )
    return result.scalar_one_or_none()


async def _recipe_is_owned(
    db: AsyncSession, recipe_id: int, owner_id: int
) -> bool:
    """Return ``True`` if ``recipe_id`` exists and is owned by ``owner_id``."""
    result = await db.execute(
        select(Recipe.id).where(
            Recipe.id == recipe_id, Recipe.owner_id == owner_id
        )
    )
    return result.scalar_one_or_none() is not None


# ---------------------------------------------------------------------------
# Brew endpoints
# ---------------------------------------------------------------------------


@router.get("", response_model=list[BrewSummary])
async def list_brews(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> list[BrewSummary]:
    """List the current user's brews (most-recent first)."""
    result = await db.execute(
        select(Brew)
        .where(Brew.owner_id == current_user.id)
        .options(selectinload(Brew.recipe))
        .order_by(Brew.created_at.desc(), Brew.id.desc())
    )
    brews = result.scalars().all()
    return [
        BrewSummary(
            id=brew.id,
            name=brew.name,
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
    """Create a new brew from a recipe owned by the current user."""
    if not await _recipe_is_owned(db, body.recipe_id, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Recipe not found or not owned",
        )

    brew = Brew(
        owner_id=current_user.id,
        recipe_id=body.recipe_id,
        name=body.name,
        status=body.status,
    )
    db.add(brew)
    await db.flush()
    await db.refresh(brew, ["events"])
    await db.commit()
    return BrewRead.model_validate(brew)


@router.get("/{brew_id}", response_model=BrewRead)
async def get_brew(
    brew_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> BrewRead:
    """Fetch a single brew (with its event timeline)."""
    brew = await _get_owned_brew(db, brew_id, current_user.id)
    if brew is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brew not found",
        )
    return BrewRead.model_validate(brew)


@router.patch("/{brew_id}", response_model=BrewRead)
async def update_brew(
    brew_id: int,
    body: BrewUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> BrewRead:
    """Apply a partial update to a brew, validating status transitions."""
    brew = await _get_owned_brew(db, brew_id, current_user.id)
    if brew is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brew not found",
        )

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
    return BrewRead.model_validate(brew)


@router.delete("/{brew_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_brew(
    brew_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> Response:
    """Delete a brew and cascade to all its events."""
    brew = await _get_owned_brew(db, brew_id, current_user.id)
    if brew is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brew not found",
        )
    await db.delete(brew)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Brew event sub-resource
# ---------------------------------------------------------------------------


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
    """Append an event to a brew's timeline."""
    brew = await _get_owned_brew(db, brew_id, current_user.id)
    if brew is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Brew not found",
        )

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
    """Apply a partial update to a single event."""
    event = await _get_owned_event(db, brew_id, event_id, current_user.id)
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
    """Delete a single event from a brew's timeline."""
    event = await _get_owned_event(db, brew_id, event_id, current_user.id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )
    await db.delete(event)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
