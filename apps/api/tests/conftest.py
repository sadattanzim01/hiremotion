from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hiremotion_api.config import Settings
from hiremotion_api.main import create_app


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
