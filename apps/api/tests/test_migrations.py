import uuid
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine, inspect, text

PROFILE_TABLES = {
    "profiles",
    "experiences",
    "projects",
    "education",
    "skills",
    "certifications",
    "awards",
    "volunteering",
    "custom_sections",
    "custom_items",
    "bullets",
}
# A string, as raw SQL gets no type adaptation.
NOW = "2026-01-01T00:00:00+00:00"
DATED = {"tags": "[]", "position": 0, "is_current": False}


def table_names(url: str) -> set[str]:
    engine = create_engine(url)
    names = set(inspect(engine).get_table_names())
    engine.dispose()
    return names


def insert(connection: Connection, table: str, **values: Any) -> str:
    row = {"id": uuid.uuid4().hex, "created_at": NOW, "updated_at": NOW, **values}
    columns = ", ".join(row)
    params = ", ".join(f":{name}" for name in row)
    connection.execute(text(f"INSERT INTO {table} ({columns}) VALUES ({params})"), row)
    return str(row["id"])


def bullet(connection: Connection, parent_column: str, parent_id: str) -> None:
    insert(connection, "bullets", tags="[]", position=0, text="x", **{parent_column: parent_id})


def add_volunteering_bullet(connection: Connection, profile_id: str) -> None:
    item = insert(
        connection, "volunteering", profile_id=profile_id, organization="x", role="y", **DATED
    )
    bullet(connection, "volunteering_id", item)


def add_custom_item_bullet(connection: Connection, profile_id: str) -> None:
    section = insert(connection, "custom_sections", profile_id=profile_id, title="x", position=0)
    item = insert(connection, "custom_items", section_id=section, title="y", **DATED)
    bullet(connection, "custom_item_id", item)


def test_upgrade_downgrade_upgrade(alembic_config: Config, db_url: str) -> None:
    command.upgrade(alembic_config, "head")
    assert table_names(db_url) >= PROFILE_TABLES

    command.downgrade(alembic_config, "base")
    assert table_names(db_url) == {"alembic_version"}

    command.upgrade(alembic_config, "head")
    assert table_names(db_url) >= PROFILE_TABLES


# Each revision that adds a bullet parent, the one before it, and how to make such a bullet.
@pytest.mark.parametrize(
    ("revision", "previous", "add_bullet"),
    [
        ("49d354451efd", "47f73d5fa1a1", add_volunteering_bullet),
        ("95b7083e811e", "49d354451efd", add_custom_item_bullet),
    ],
)
def test_downgrade_drops_bullets_of_removed_parents(
    alembic_config: Config, db_url: str, revision: str, previous: str, add_bullet: Any
) -> None:
    command.upgrade(alembic_config, revision)
    engine = create_engine(db_url)
    with engine.begin() as connection:
        profile = insert(connection, "profiles", full_name="Ada", links="[]")
        kept = insert(
            connection, "experiences", profile_id=profile, company="x", title="y", **DATED
        )
        bullet(connection, "experience_id", kept)
        add_bullet(connection, profile)
    engine.dispose()

    command.downgrade(alembic_config, previous)
    engine = create_engine(db_url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM bullets")).scalar_one() == 1
    engine.dispose()


def test_models_match_migrations(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")
    # Raises if autogenerate would write a new migration.
    command.check(alembic_config)
