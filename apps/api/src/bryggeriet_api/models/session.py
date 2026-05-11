"""Session ORM model (DB-backed opaque session tokens)."""

from __future__ import annotations

import ipaddress
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bryggeriet_api.db import Base

if TYPE_CHECKING:
    from bryggeriet_api.models.user import User


class Session(Base):
    """A server-side session record keyed by an opaque token.

    The Python class name shadows ``sqlalchemy.orm.Session``. In this codebase
    the SQLAlchemy session is always imported as ``AsyncSession`` from
    ``sqlalchemy.ext.asyncio``, so the name collision is purely lexical and
    never produces import confusion.
    """

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    user_agent: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ip_inet: Mapped[ipaddress.IPv4Address | ipaddress.IPv6Address | None] = mapped_column(
        INET,
        nullable=True,
    )

    user: Mapped[User] = relationship("User", back_populates="sessions")
