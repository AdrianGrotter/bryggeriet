"""User ORM model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, Identity, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bryggeriet_api.db import Base

if TYPE_CHECKING:
    from bryggeriet_api.models.brew import Brew
    from bryggeriet_api.models.recipe import Recipe
    from bryggeriet_api.models.session import Session


class User(Base):
    """A Bryggeriet user account."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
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

    sessions: Mapped[list[Session]] = relationship(
        "Session",
        back_populates="user",
        passive_deletes=True,
    )
    recipes: Mapped[list[Recipe]] = relationship(
        "Recipe",
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    brews: Mapped[list[Brew]] = relationship(
        "Brew",
        back_populates="owner",
        cascade="all, delete-orphan",
    )
