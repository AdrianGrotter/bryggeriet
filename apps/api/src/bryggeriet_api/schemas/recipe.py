"""Pydantic schemas for the recipe endpoints."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Child schemas: grains
# ---------------------------------------------------------------------------


class RecipeGrainWrite(BaseModel):
    """Inbound representation of a grain line item."""

    name: str = Field(min_length=1, max_length=200)
    amount_g: Decimal
    ebc: Decimal | None = None


class RecipeGrainRead(RecipeGrainWrite):
    """Outbound representation of a grain line item."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int


# ---------------------------------------------------------------------------
# Child schemas: yeasts
# ---------------------------------------------------------------------------


class RecipeYeastWrite(BaseModel):
    """Inbound representation of a yeast line item."""

    name: str = Field(min_length=1, max_length=200)
    amount_g: Decimal


class RecipeYeastRead(RecipeYeastWrite):
    """Outbound representation of a yeast line item."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int


# ---------------------------------------------------------------------------
# Child schemas: hops
# ---------------------------------------------------------------------------


class RecipeHopWrite(BaseModel):
    """Inbound representation of a hop addition."""

    name: str = Field(min_length=1, max_length=200)
    amount_g: Decimal
    alpha_acid_pct: Decimal | None = None
    duration_min: int
    is_dry_hop: bool = False
    is_fwh: bool = False


class RecipeHopRead(RecipeHopWrite):
    """Outbound representation of a hop addition."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int


# ---------------------------------------------------------------------------
# Child schemas: additionals
# ---------------------------------------------------------------------------


class RecipeAdditionalWrite(BaseModel):
    """Inbound representation of an additional ingredient."""

    name: str = Field(min_length=1, max_length=200)
    amount_g: Decimal
    duration_min: int | None = None


class RecipeAdditionalRead(RecipeAdditionalWrite):
    """Outbound representation of an additional ingredient."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int


# ---------------------------------------------------------------------------
# Child schemas: mashings
# ---------------------------------------------------------------------------


class RecipeMashingWrite(BaseModel):
    """Inbound representation of a mashing step."""

    duration_min: int
    temperature_c: Decimal


class RecipeMashingRead(RecipeMashingWrite):
    """Outbound representation of a mashing step."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int


# ---------------------------------------------------------------------------
# Child schemas: fermentations
# ---------------------------------------------------------------------------


class RecipeFermentationWrite(BaseModel):
    """Inbound representation of a fermentation step."""

    duration_days: int
    temperature_c: Decimal


class RecipeFermentationRead(RecipeFermentationWrite):
    """Outbound representation of a fermentation step."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int


# ---------------------------------------------------------------------------
# Parent schemas: recipe
# ---------------------------------------------------------------------------


class RecipeBase(BaseModel):
    """Scalar fields shared between the write and read recipe schemas."""

    name: str = Field(min_length=1, max_length=200)
    target_og: Decimal | None = None
    target_fg: Decimal | None = None
    target_abv: Decimal | None = None
    target_ibu: Decimal | None = None
    target_ebc: Decimal | None = None
    boil_time_min: int | None = None
    target_volume_l: Decimal | None = None
    carb_co2_volumes: Decimal | None = None
    carb_time_days: int | None = None
    carb_pressure_bar: Decimal | None = None
    carb_temperature_c: Decimal | None = None
    priming_sugar_type: str | None = Field(default=None, max_length=50)
    priming_sugar_g: Decimal | None = None
    notes: str | None = None


class RecipeWrite(RecipeBase):
    """Body for ``POST`` and ``PUT`` recipe endpoints."""

    grains: list[RecipeGrainWrite] = Field(default_factory=list)
    yeasts: list[RecipeYeastWrite] = Field(default_factory=list)
    hops: list[RecipeHopWrite] = Field(default_factory=list)
    additionals: list[RecipeAdditionalWrite] = Field(default_factory=list)
    mashings: list[RecipeMashingWrite] = Field(default_factory=list)
    fermentations: list[RecipeFermentationWrite] = Field(default_factory=list)


class RecipeRead(RecipeBase):
    """Outbound representation of a recipe with all of its children."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    owner_name: str
    created_at: datetime
    updated_at: datetime
    grains: list[RecipeGrainRead] = Field(default_factory=list)
    yeasts: list[RecipeYeastRead] = Field(default_factory=list)
    hops: list[RecipeHopRead] = Field(default_factory=list)
    additionals: list[RecipeAdditionalRead] = Field(default_factory=list)
    mashings: list[RecipeMashingRead] = Field(default_factory=list)
    fermentations: list[RecipeFermentationRead] = Field(default_factory=list)


class RecipeSummary(BaseModel):
    """Compact representation used by the list endpoint."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    owner_name: str
    target_volume_l: Decimal | None = None
    target_abv: Decimal | None = None
    created_at: datetime
    updated_at: datetime
