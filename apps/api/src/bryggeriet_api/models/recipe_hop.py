"""RecipeHop ORM model."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Identity, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bryggeriet_api.db import Base

if TYPE_CHECKING:
    from bryggeriet_api.models.recipe import Recipe


class RecipeHop(Base):
    """A hop addition belonging to a recipe."""

    __tablename__ = "recipe_hops"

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
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    amount_g: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    alpha_acid_pct: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    is_dry_hop: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=func.false(),
    )
    is_fwh: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=func.false(),
    )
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

    recipe: Mapped[Recipe] = relationship("Recipe", back_populates="hops")
