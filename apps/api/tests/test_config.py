from pathlib import Path

import pytest

from hiremotion_api.config import Settings


def test_defaults_use_sqlite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings = Settings(_env_file=None)
    assert settings.database_url.startswith("sqlite:///")
    assert settings.storage_backend == "local"


def test_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/x")
    monkeypatch.setenv("FILES_DIR", "/data/files")
    monkeypatch.setenv("TEMPLATES_DIR", "/app/templates")
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    settings = Settings(_env_file=None)
    assert settings.database_url == "postgresql+psycopg://u:p@db:5432/x"
    assert settings.files_dir == Path("/data/files")
    assert settings.templates_dir == Path("/app/templates")
    assert settings.cors_origins == ["http://a.test", "http://b.test"]
    assert settings.log_level == "DEBUG"


def test_templates_dir_defaults_to_the_repo_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TEMPLATES_DIR", raising=False)
    templates_dir = Settings(_env_file=None).templates_dir
    assert templates_dir.parts[-2:] == ("packages", "templates")
    assert (templates_dir.parent / "templates").is_dir()
