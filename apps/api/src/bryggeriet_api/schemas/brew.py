"""Pydantic schemas for the brew and brew-event endpoints."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


BrewStatus = Literal[
    "planned",
    "brewing",
    "fermenting",
    "conditioning",
    "completed",
    "abandoned",
]

BrewEventKind = Literal[
    "note",
    "gravity_reading",
    "temperature_reading",
    "dry_hop",
    "racking",
    "bottling",
    "sampling",
    "other",
]


# ---------------------------------------------------------------------------
# Brew event schemas
# ---------------------------------------------------------------------------


class BrewEventCreate(BaseModel):
    """Inbound payload for ``POST /api/brews/{brew_id}/events``."""

    kind: BrewEventKind
    occurred_at: datetime | None = None
    note: str | None = None
    payload: dict[str, Any] | None = None


class BrewEventUpdate(BaseModel):
    """Inbound payload for ``PATCH /api/brews/{brew_id}/events/{event_id}``."""

    kind: BrewEventKind | None = None
    occurred_at: datetime | None = None
    note: str | None = None
    payload: dict[str, Any] | None = None


class BrewEventRead(BaseModel):
    """Outbound representation of a brew event."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: BrewEventKind
    occurred_at: datetime
    note: str | None
    payload: dict[str, Any] | None
    created_at: datetime


# ---------------------------------------------------------------------------
# Brew schemas
# ---------------------------------------------------------------------------


class BrewCreate(BaseModel):
    """Inbound payload for ``POST /api/brews``."""

    recipe_id: int
    name: str = Field(min_length=1, max_length=200)
    status: BrewStatus = "planned"


class BrewUpdate(BaseModel):
    """Inbound payload for ``PATCH /api/brews/{brew_id}``.

    All fields optional. ``recipe_id`` is deliberately omitted — to brew the
    same recipe again, create a new brew rather than rewriting an existing one.
    """

    name: str | None = Field(default=None, min_length=1, max_length=200)
    status: BrewStatus | None = None
    actual_og: Decimal | None = None
    actual_fg: Decimal | None = None
    actual_abv: Decimal | None = None
    actual_ibu: Decimal | None = None
    actual_ebc: Decimal | None = None
    actual_volume_l: Decimal | None = None
    notes: str | None = None
    brewed_at: datetime | None = None
    completed_at: datetime | None = None


class BrewRead(BaseModel):
    """Outbound representation of a brew with its event timeline."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    owner_name: str
    recipe_id: int
    name: str
    status: BrewStatus
    actual_og: Decimal | None
    actual_fg: Decimal | None
    actual_abv: Decimal | None
    actual_ibu: Decimal | None
    actual_ebc: Decimal | None
    actual_volume_l: Decimal | None
    notes: str | None
    brewed_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    events: list[BrewEventRead]


class BrewSummary(BaseModel):
    """Compact representation used by the list endpoint.

    ``recipe_name`` is joined from the related recipe row; the router is
    responsible for eager-loading ``Brew.recipe`` to avoid N+1.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    owner_name: str
    status: BrewStatus
    recipe_id: int
    recipe_name: str
    brewed_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime
