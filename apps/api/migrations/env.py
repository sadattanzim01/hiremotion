from logging.config import fileConfig
from typing import Any, Literal

from alembic import context
from alembic.autogenerate.api import AutogenContext
from sqlalchemy import Connection
from sqlmodel import SQLModel
from sqlmodel.sql.sqltypes import AutoString

import hiremotion_api.models  # noqa: F401  registers tables on SQLModel.metadata
from hiremotion_api.config import get_settings
from hiremotion_api.db import make_engine
from hiremotion_api.models.base import JSONDocument, UTCDateTime

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = SQLModel.metadata
database_url = config.get_main_option("sqlalchemy.url") or get_settings().database_url


def render_item(type_: str, obj: Any, autogen_context: AutogenContext) -> str | Literal[False]:
    # Write the app's column types as plain SQLAlchemy, so migrations never import app code.
    if type_ != "type":
        return False
    if isinstance(obj, AutoString):
        return "sa.String()"
    if isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    if isinstance(obj, JSONDocument):
        autogen_context.imports.add("from sqlalchemy.dialects import postgresql")
        return 'sa.JSON().with_variant(postgresql.JSONB(), "postgresql")'
    return False


def configure(connection: Connection | None = None) -> None:
    context.configure(
        connection=connection,
        url=None if connection is not None else database_url,
        target_metadata=target_metadata,
        # SQLite cannot ALTER most columns; batch mode recreates the table instead.
        render_as_batch=database_url.startswith("sqlite"),
        compare_type=True,
        render_item=render_item,
        literal_binds=connection is None,
    )


if context.is_offline_mode():
    configure()
    with context.begin_transaction():
        context.run_migrations()
else:
    # Off while migrating: a SQLite batch migration drops and recreates tables,
    # which would cascade-delete child rows.
    engine = make_engine(database_url, sqlite_foreign_keys=False)
    with engine.connect() as connection:
        configure(connection)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
