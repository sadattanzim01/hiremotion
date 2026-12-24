"""Add custom sections and their items.

Custom items hold bullets, so bullets get a fifth parent.

Revision ID: 95b7083e811e
Revises: 49d354451efd
Create Date: 2026-12-23 22:05:07.666986
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

PARENTS_BEFORE = ("experience_id", "project_id", "education_id", "volunteering_id")
PARENTS_AFTER = (*PARENTS_BEFORE, "custom_item_id")


def one_parent(columns: Sequence[str]) -> str:
    # CAST makes the sum work on Postgres as well as SQLite.
    return " + ".join(f"CAST({c} IS NOT NULL AS INTEGER)" for c in columns) + " = 1"


revision: str = "95b7083e811e"
down_revision: str | None = "49d354451efd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "custom_sections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_custom_sections_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_custom_sections")),
    )
    with op.batch_alter_table("custom_sections", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_custom_sections_profile_id"), ["profile_id"], unique=False
        )

    op.create_table(
        "custom_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tags", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.String(), nullable=True),
        sa.Column("end_date", sa.String(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("subtitle", sa.String(), nullable=True),
        sa.Column("location", sa.String(), nullable=True),
        sa.Column("url", sa.String(), nullable=True),
        sa.Column("section_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "NOT (is_current AND end_date IS NOT NULL)",
            name=op.f("ck_custom_items_current_has_no_end"),
        ),
        sa.ForeignKeyConstraint(
            ["section_id"],
            ["custom_sections.id"],
            name=op.f("fk_custom_items_section_id_custom_sections"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_custom_items")),
    )
    with op.batch_alter_table("custom_items", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_custom_items_section_id"), ["section_id"], unique=False
        )

    with op.batch_alter_table("bullets", schema=None) as batch_op:
        batch_op.add_column(sa.Column("custom_item_id", sa.Uuid(), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_bullets_custom_item_id"), ["custom_item_id"], unique=False
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_bullets_custom_item_id_custom_items"),
            "custom_items",
            ["custom_item_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.drop_constraint(op.f("ck_bullets_one_parent"), type_="check")
        batch_op.create_check_constraint(op.f("ck_bullets_one_parent"), one_parent(PARENTS_AFTER))


def downgrade() -> None:
    # These bullets would have no parent left.
    op.execute("DELETE FROM bullets WHERE custom_item_id IS NOT NULL")
    with op.batch_alter_table("bullets", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_bullets_one_parent"), type_="check")
        batch_op.create_check_constraint(op.f("ck_bullets_one_parent"), one_parent(PARENTS_BEFORE))
        batch_op.drop_constraint(
            batch_op.f("fk_bullets_custom_item_id_custom_items"), type_="foreignkey"
        )
        batch_op.drop_index(batch_op.f("ix_bullets_custom_item_id"))
        batch_op.drop_column("custom_item_id")

    with op.batch_alter_table("custom_items", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_custom_items_section_id"))

    op.drop_table("custom_items")
    with op.batch_alter_table("custom_sections", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_custom_sections_profile_id"))

    op.drop_table("custom_sections")
