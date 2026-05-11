"""recipes and children

Revision ID: 0002
Revises: 0001_initial_users_sessions
Create Date: 2026-05-11

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001_initial_users_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create ``recipes`` and its six child tables."""
    op.create_table(
        "recipes",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("target_og", sa.Numeric(4, 3), nullable=True),
        sa.Column("target_fg", sa.Numeric(4, 3), nullable=True),
        sa.Column("target_abv", sa.Numeric(4, 2), nullable=True),
        sa.Column("target_ibu", sa.Numeric(5, 1), nullable=True),
        sa.Column("target_ebc", sa.Numeric(5, 1), nullable=True),
        sa.Column("boil_time_min", sa.Integer(), nullable=True),
        sa.Column("target_volume_l", sa.Numeric(6, 2), nullable=True),
        sa.Column("carb_co2_volumes", sa.Numeric(4, 2), nullable=True),
        sa.Column("carb_time_days", sa.Integer(), nullable=True),
        sa.Column("carb_pressure_bar", sa.Numeric(4, 2), nullable=True),
        sa.Column("carb_temperature_c", sa.Numeric(4, 1), nullable=True),
        sa.Column("priming_sugar_type", sa.String(length=50), nullable=True),
        sa.Column("priming_sugar_g", sa.Numeric(6, 1), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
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
            name="fk_recipes_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipes"),
    )
    op.create_index(
        "ix_recipes_owner_name",
        "recipes",
        ["owner_id", "name"],
    )

    op.create_table(
        "recipe_grains",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("recipe_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("amount_g", sa.Numeric(7, 1), nullable=False),
        sa.Column("ebc", sa.Numeric(5, 1), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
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
            ["recipe_id"],
            ["recipes.id"],
            name="fk_recipe_grains_recipe_id_recipes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipe_grains"),
        sa.UniqueConstraint(
            "recipe_id",
            "position",
            name="uq_recipe_grains_recipe_position",
        ),
    )

    op.create_table(
        "recipe_yeasts",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("recipe_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("amount_g", sa.Numeric(6, 2), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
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
            ["recipe_id"],
            ["recipes.id"],
            name="fk_recipe_yeasts_recipe_id_recipes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipe_yeasts"),
        sa.UniqueConstraint(
            "recipe_id",
            "position",
            name="uq_recipe_yeasts_recipe_position",
        ),
    )

    op.create_table(
        "recipe_hops",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("recipe_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("amount_g", sa.Numeric(6, 2), nullable=False),
        sa.Column("alpha_acid_pct", sa.Numeric(4, 2), nullable=True),
        sa.Column("duration_min", sa.Integer(), nullable=False),
        sa.Column(
            "is_dry_hop",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_fwh",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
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
            ["recipe_id"],
            ["recipes.id"],
            name="fk_recipe_hops_recipe_id_recipes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipe_hops"),
        sa.UniqueConstraint(
            "recipe_id",
            "position",
            name="uq_recipe_hops_recipe_position",
        ),
    )

    op.create_table(
        "recipe_additionals",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("recipe_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("amount_g", sa.Numeric(7, 1), nullable=False),
        sa.Column("duration_min", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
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
            ["recipe_id"],
            ["recipes.id"],
            name="fk_recipe_additionals_recipe_id_recipes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipe_additionals"),
        sa.UniqueConstraint(
            "recipe_id",
            "position",
            name="uq_recipe_additionals_recipe_position",
        ),
    )

    op.create_table(
        "recipe_mashings",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("recipe_id", sa.BigInteger(), nullable=False),
        sa.Column("duration_min", sa.Integer(), nullable=False),
        sa.Column("temperature_c", sa.Numeric(4, 1), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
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
            ["recipe_id"],
            ["recipes.id"],
            name="fk_recipe_mashings_recipe_id_recipes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipe_mashings"),
        sa.UniqueConstraint(
            "recipe_id",
            "position",
            name="uq_recipe_mashings_recipe_position",
        ),
    )

    op.create_table(
        "recipe_fermentations",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("recipe_id", sa.BigInteger(), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("temperature_c", sa.Numeric(4, 1), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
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
            ["recipe_id"],
            ["recipes.id"],
            name="fk_recipe_fermentations_recipe_id_recipes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_recipe_fermentations"),
        sa.UniqueConstraint(
            "recipe_id",
            "position",
            name="uq_recipe_fermentations_recipe_position",
        ),
    )


def downgrade() -> None:
    """Drop child tables in reverse-alphabetical order, then ``recipes``."""
    op.drop_table("recipe_yeasts")
    op.drop_table("recipe_mashings")
    op.drop_table("recipe_hops")
    op.drop_table("recipe_grains")
    op.drop_table("recipe_fermentations")
    op.drop_table("recipe_additionals")
    op.drop_index("ix_recipes_owner_name", table_name="recipes")
    op.drop_table("recipes")
