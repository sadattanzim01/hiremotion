import os
from collections.abc import Iterator
from pathlib import Path

import pytest
import redis
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, make_url, text

from hiremotion_api.config import Settings
from hiremotion_api.db import make_engine
from hiremotion_api.main import create_app

API_DIR = Path(__file__).resolve().parents[1]

# Optional Postgres for database tests. Its schema is wiped, so the name must end in _test.
POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL")
# Optional Redis for queue tests. Its database is wiped.
REDIS_URL = os.environ.get("TEST_REDIS_URL")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        files_dir=tmp_path / "files",
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def reset_postgres(url: str) -> None:
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        raise RuntimeError(f"TEST_POSTGRES_URL database {database!r} must end in _test")
    engine = make_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()


@pytest.fixture(params=["sqlite", "postgres"])
def db_url(request: pytest.FixtureRequest, tmp_path: Path) -> str:
    """An empty database, on each backend that is available."""
    if request.param == "sqlite":
        return f"sqlite:///{tmp_path / 'db.sqlite'}"
    if POSTGRES_URL is None:
        pytest.skip("TEST_POSTGRES_URL is not set")
    reset_postgres(POSTGRES_URL)
    return POSTGRES_URL


@pytest.fixture
def alembic_config(db_url: str) -> Config:
    config = Config(API_DIR / "alembic.ini")
    config.set_main_option("sqlalchemy.url", db_url)
    return config


@pytest.fixture
def engine(alembic_config: Config, db_url: str) -> Iterator[Engine]:
    """An engine on a database built by the migrations, not by create_all."""
    command.upgrade(alembic_config, "head")
    engine = make_engine(db_url)
    yield engine
    engine.dispose()


@pytest.fixture
def api_client(engine: Engine, db_url: str, tmp_path: Path) -> Iterator[TestClient]:
    """A client whose app uses the migrated database, on each available backend."""
    settings = Settings(_env_file=None, database_url=db_url, files_dir=tmp_path / "files")
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def redis_url() -> str:
    """An empty Redis database, when TEST_REDIS_URL is set."""
    if REDIS_URL is None:
        pytest.skip("TEST_REDIS_URL is not set")
    client = redis.Redis.from_url(REDIS_URL)
    client.flushdb()
    client.close()
    return REDIS_URL
