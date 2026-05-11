"""Brew ORM model."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Identity, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bryggeriet_api.db import Base

if TYPE_CHECKING:
    from bryggeriet_api.models.brew_event import BrewEvent
    from bryggeriet_api.models.recipe import Recipe
    from bryggeriet_api.models.user import User


BREW_STATUSES: tuple[str, ...] = (
    "planned",
    "brewing",
    "fermenting",
    "conditioning",
    "completed",
    "abandoned",
)


class Brew(Base):
    """An instance of brewing a recipe."""

    __tablename__ = "brews"

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True,
    )
    owner_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    recipe_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recipes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="planned",
    )
    actual_og: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    actual_fg: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    actual_abv: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    actual_ibu: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    actual_ebc: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    actual_volume_l: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    brewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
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

    owner: Mapped[User] = relationship("User", back_populates="brews")
    recipe: Mapped[Recipe] = relationship("Recipe", back_populates="brews")
    events: Mapped[list[BrewEvent]] = relationship(
        "BrewEvent",
        back_populates="brew",
        cascade="all, delete-orphan",
        order_by="BrewEvent.occurred_at",
    )
