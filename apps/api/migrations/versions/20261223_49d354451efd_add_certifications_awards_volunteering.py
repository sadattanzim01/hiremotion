"""Add certifications, awards and volunteering.

Volunteering items hold bullets, so bullets get a fourth parent.

Revision ID: 49d354451efd
Revises: 47f73d5fa1a1
Create Date: 2026-12-23 15:55:03.789768
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

PARENTS_BEFORE = ("experience_id", "project_id", "education_id")
PARENTS_AFTER = (*PARENTS_BEFORE, "volunteering_id")


def one_parent(columns: Sequence[str]) -> str:
    # CAST makes the sum work on Postgres as well as SQLite.
    return " + ".join(f"CAST({c} IS NOT NULL AS INTEGER)" for c in columns) + " = 1"


revision: str = "49d354451efd"
down_revision: str | None = "47f73d5fa1a1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "awards",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tags", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("issuer", sa.String(), nullable=True),
        sa.Column("date", sa.String(), nullable=True),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_awards_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_awards")),
    )
    with op.batch_alter_table("awards", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_awards_profile_id"), ["profile_id"], unique=False)

    op.create_table(
        "certifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tags", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("issuer", sa.String(), nullable=True),
        sa.Column("issue_date", sa.String(), nullable=True),
        sa.Column("expiry_date", sa.String(), nullable=True),
        sa.Column("credential_id", sa.String(), nullable=True),
        sa.Column("url", sa.String(), nullable=True),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_certifications_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_certifications")),
    )
    with op.batch_alter_table("certifications", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_certifications_profile_id"), ["profile_id"], unique=False
        )

    op.create_table(
        "volunteering",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tags", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.String(), nullable=True),
        sa.Column("end_date", sa.String(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("organization", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("location", sa.String(), nullable=True),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "NOT (is_current AND end_date IS NOT NULL)",
            name=op.f("ck_volunteering_current_has_no_end"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["profiles.id"],
            name=op.f("fk_volunteering_profile_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_volunteering")),
    )
    with op.batch_alter_table("volunteering", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_volunteering_profile_id"), ["profile_id"], unique=False
        )

    with op.batch_alter_table("bullets", schema=None) as batch_op:
        batch_op.add_column(sa.Column("volunteering_id", sa.Uuid(), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_bullets_volunteering_id"), ["volunteering_id"], unique=False
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_bullets_volunteering_id_volunteering"),
            "volunteering",
            ["volunteering_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.drop_constraint(op.f("ck_bullets_one_parent"), type_="check")
        batch_op.create_check_constraint(op.f("ck_bullets_one_parent"), one_parent(PARENTS_AFTER))


def downgrade() -> None:
    # These bullets would have no parent left.
    op.execute("DELETE FROM bullets WHERE volunteering_id IS NOT NULL")
    with op.batch_alter_table("bullets", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_bullets_one_parent"), type_="check")
        batch_op.create_check_constraint(op.f("ck_bullets_one_parent"), one_parent(PARENTS_BEFORE))
        batch_op.drop_constraint(
            batch_op.f("fk_bullets_volunteering_id_volunteering"), type_="foreignkey"
        )
        batch_op.drop_index(batch_op.f("ix_bullets_volunteering_id"))
        batch_op.drop_column("volunteering_id")

    with op.batch_alter_table("volunteering", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_volunteering_profile_id"))

    op.drop_table("volunteering")
    with op.batch_alter_table("certifications", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_certifications_profile_id"))

    op.drop_table("certifications")
    with op.batch_alter_table("awards", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_awards_profile_id"))

    op.drop_table("awards")
