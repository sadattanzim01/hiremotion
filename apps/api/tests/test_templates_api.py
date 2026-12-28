from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hiremotion_api.config import Settings
from hiremotion_api.main import create_app
from templates_helpers import write_template


@pytest.fixture
def templates_dir(tmp_path: Path) -> Path:
    root = tmp_path / "templates"
    write_template(root, "generic")
    write_template(root, "broken", version="one")
    return root


@pytest.fixture
def client(tmp_path: Path, templates_dir: Path) -> Iterator[TestClient]:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        files_dir=tmp_path / "files",
        templates_dir=templates_dir,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def test_list_templates(client: TestClient) -> None:
    response = client.get("/templates")

    assert response.status_code == 200
    body = response.json()
    assert [template["id"] for template in body["templates"]] == ["generic"]
    assert body["templates"][0]["main"] == "template.tex"
    assert [error["folder"] for error in body["errors"]] == ["broken"]
    assert "version" in body["errors"][0]["message"]


def test_list_sees_new_templates_without_a_restart(client: TestClient, templates_dir: Path) -> None:
    write_template(templates_dir, "added")

    ids = [template["id"] for template in client.get("/templates").json()["templates"]]

    assert ids == ["added", "generic"]


def test_read_template(client: TestClient) -> None:
    response = client.get("/templates/generic")

    assert response.status_code == 200
    assert response.json()["name"] == "Generic"


@pytest.mark.parametrize(
    "path",
    [
        "/templates/missing",
        "/templates/broken",
        "/templates/..",
        "/templates/..%2Fgeneric",
        "/templates/..%2F..%2Fetc%2Fpasswd",
        "/templates/%2Fetc%2Fpasswd",
        "/templates/%2Ftmp",
        "/templates/generic%2F..%2Fgeneric",
    ],
)
def test_unknown_and_path_like_ids_are_404(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404
