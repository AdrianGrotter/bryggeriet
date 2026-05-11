"""RecipeFermentation ORM model."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Identity, Integer, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bryggeriet_api.db import Base

if TYPE_CHECKING:
    from bryggeriet_api.models.recipe import Recipe


class RecipeFermentation(Base):
    """A fermentation step belonging to a recipe."""

    __tablename__ = "recipe_fermentations"

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True,
    )
    recipe_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recipes.id", ondelete="CASCADE"),
        nullable=False,
    )
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    temperature_c: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    recipe: Mapped[Recipe] = relationship("Recipe", back_populates="fermentations")
