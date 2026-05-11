"""brews and brew events

Revision ID: 0003
Revises: 0002
Create Date: 2026-05-11

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create ``brews`` and ``brew_events`` tables."""
    op.create_table(
        "brews",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("recipe_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'planned'"),
            nullable=False,
        ),
        sa.Column("actual_og", sa.Numeric(4, 3), nullable=True),
        sa.Column("actual_fg", sa.Numeric(4, 3), nullable=True),
        sa.Column("actual_abv", sa.Numeric(4, 2), nullable=True),
        sa.Column("actual_ibu", sa.Numeric(5, 1), nullable=True),
        sa.Column("actual_ebc", sa.Numeric(5, 1), nullable=True),
        sa.Column("actual_volume_l", sa.Numeric(6, 2), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("brewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_brews_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recipe_id"],
            ["recipes.id"],
            name="fk_brews_recipe_id_recipes",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_brews"),
        sa.CheckConstraint(
            "status IN ('planned','brewing','fermenting','conditioning','completed','abandoned')",
            name="ck_brews_status",
        ),
    )
    op.create_index(
        "ix_brews_owner_status",
        "brews",
        ["owner_id", "status"],
    )
    op.create_index(
        "ix_brews_recipe_id",
        "brews",
        ["recipe_id"],
    )

    op.create_table(
        "brew_events",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("brew_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["brew_id"],
            ["brews.id"],
            name="fk_brew_events_brew_id_brews",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_brew_events"),
        sa.CheckConstraint(
            "kind IN ('note','gravity_reading','temperature_reading','dry_hop','racking','bottling','sampling','other')",
            name="ck_brew_events_kind",
        ),
    )
    op.create_index(
        "ix_brew_events_brew_occurred",
        "brew_events",
        ["brew_id", "occurred_at"],
    )


def downgrade() -> None:
    """Drop ``brew_events`` then ``brews``."""
    op.drop_index("ix_brew_events_brew_occurred", table_name="brew_events")
    op.drop_table("brew_events")
    op.drop_index("ix_brews_recipe_id", table_name="brews")
    op.drop_index("ix_brews_owner_status", table_name="brews")
    op.drop_table("brews")
