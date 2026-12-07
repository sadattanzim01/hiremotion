from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection
from sqlmodel import SQLModel

import hiremotion_api.models  # noqa: F401  registers tables on SQLModel.metadata
from hiremotion_api.config import get_settings
from hiremotion_api.db import make_engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = SQLModel.metadata
database_url = config.get_main_option("sqlalchemy.url") or get_settings().database_url


def configure(connection: Connection | None = None) -> None:
    context.configure(
        connection=connection,
        url=None if connection is not None else database_url,
        target_metadata=target_metadata,
        # SQLite cannot ALTER most columns; batch mode recreates the table instead.
        render_as_batch=database_url.startswith("sqlite"),
        compare_type=True,
        literal_binds=connection is None,
    )


if context.is_offline_mode():
    configure()
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = make_engine(database_url)
    with engine.connect() as connection:
        configure(connection)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
