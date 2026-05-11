"""Recipe ORM model."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Identity, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bryggeriet_api.db import Base

if TYPE_CHECKING:
    from bryggeriet_api.models.brew import Brew
    from bryggeriet_api.models.recipe_additional import RecipeAdditional
    from bryggeriet_api.models.recipe_fermentation import RecipeFermentation
    from bryggeriet_api.models.recipe_grain import RecipeGrain
    from bryggeriet_api.models.recipe_hop import RecipeHop
    from bryggeriet_api.models.recipe_mashing import RecipeMashing
    from bryggeriet_api.models.recipe_yeast import RecipeYeast
    from bryggeriet_api.models.user import User


class Recipe(Base):
    """A homebrew recipe owned by a user."""

    __tablename__ = "recipes"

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
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    target_og: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    target_fg: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    target_abv: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    target_ibu: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    target_ebc: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    boil_time_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    target_volume_l: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    carb_co2_volumes: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    carb_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    carb_pressure_bar: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    carb_temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    priming_sugar_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    priming_sugar_g: Mapped[Decimal | None] = mapped_column(Numeric(6, 1), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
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

    owner: Mapped[User] = relationship("User", back_populates="recipes")
    grains: Mapped[list[RecipeGrain]] = relationship(
        "RecipeGrain",
        back_populates="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeGrain.position",
    )
    yeasts: Mapped[list[RecipeYeast]] = relationship(
        "RecipeYeast",
        back_populates="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeYeast.position",
    )
    hops: Mapped[list[RecipeHop]] = relationship(
        "RecipeHop",
        back_populates="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeHop.position",
    )
    additionals: Mapped[list[RecipeAdditional]] = relationship(
        "RecipeAdditional",
        back_populates="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeAdditional.position",
    )
    mashings: Mapped[list[RecipeMashing]] = relationship(
        "RecipeMashing",
        back_populates="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeMashing.position",
    )
    fermentations: Mapped[list[RecipeFermentation]] = relationship(
        "RecipeFermentation",
        back_populates="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeFermentation.position",
    )
    brews: Mapped[list[Brew]] = relationship(
        "Brew",
        back_populates="recipe",
    )
