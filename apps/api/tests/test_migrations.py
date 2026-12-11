from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

PROFILE_TABLES = {"profiles", "experiences", "projects", "education", "skills", "bullets"}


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


def test_models_match_migrations(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")
    # Raises if autogenerate would write a new migration.
    command.check(alembic_config)
