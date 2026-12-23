import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

# A string, as raw SQL gets no type adaptation.
NOW = "2026-01-01T00:00:00+00:00"

PROFILE_TABLES = {
    "profiles",
    "experiences",
    "projects",
    "education",
    "skills",
    "certifications",
    "awards",
    "volunteering",
    "bullets",
}


def table_names(url: str) -> set[str]:
    engine = create_engine(url)
    names = set(inspect(engine).get_table_names())
    engine.dispose()
    return names


def test_upgrade_downgrade_upgrade(alembic_config: Config, db_url: str) -> None:
    command.upgrade(alembic_config, "head")
    assert table_names(db_url) >= PROFILE_TABLES

    command.downgrade(alembic_config, "base")
    assert table_names(db_url) == {"alembic_version"}

    command.upgrade(alembic_config, "head")
    assert table_names(db_url) >= PROFILE_TABLES


def test_downgrade_drops_volunteering_bullets(alembic_config: Config, db_url: str) -> None:
    command.upgrade(alembic_config, "head")
    engine = create_engine(db_url)
    profile, item, kept, dropped = (uuid.uuid4().hex for _ in range(4))
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO profiles (id, created_at, updated_at, full_name, links)"
                " VALUES (:id, :now, :now, 'Ada', '[]')"
            ),
            {"id": profile, "now": NOW},
        )
        for table, extra in (
            ("experiences", "company, title"),
            ("volunteering", "organization, role"),
        ):
            connection.execute(
                text(
                    f"INSERT INTO {table} (id, created_at, updated_at, tags, position,"
                    f" is_current, profile_id, {extra})"
                    " VALUES (:id, :now, :now, '[]', 0, false, :profile, 'x', 'y')"
                ),
                {"id": item if table == "volunteering" else kept, "now": NOW, "profile": profile},
            )
        for bullet, column, parent in (
            (kept, "experience_id", kept),
            (dropped, "volunteering_id", item),
        ):
            connection.execute(
                text(
                    "INSERT INTO bullets (id, created_at, updated_at, tags, position, text,"
                    f" {column}) VALUES (:id, :now, :now, '[]', 0, 'x', :parent)"
                ),
                {"id": bullet, "now": NOW, "parent": parent},
            )
    engine.dispose()

    command.downgrade(alembic_config, "47f73d5fa1a1")
    engine = create_engine(db_url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM bullets")).scalar_one() == 1
    engine.dispose()


def test_models_match_migrations(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")
    # Raises if autogenerate would write a new migration.
    command.check(alembic_config)
