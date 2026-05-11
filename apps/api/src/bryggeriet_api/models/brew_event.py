"""BrewEvent ORM model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Identity, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bryggeriet_api.db import Base

if TYPE_CHECKING:
    from bryggeriet_api.models.brew import Brew


BREW_EVENT_KINDS: tuple[str, ...] = (
    "note",
    "gravity_reading",
    "temperature_reading",
    "dry_hop",
    "racking",
    "bottling",
    "sampling",
    "other",
)


class BrewEvent(Base):
    """A log entry recorded against a brew."""

    __tablename__ = "brew_events"

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True,
    )
    brew_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("brews.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    brew: Mapped[Brew] = relationship("Brew", back_populates="events")
