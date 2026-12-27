"""The API, Redis and the worker together, against a fake sandbox and, if one is
running, the real one (TEST_LATEX_SANDBOX_URL)."""

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hiremotion_api.config import Settings
from hiremotion_api.main import create_app

from hiremotion_workers.config import WorkerConfig
from hiremotion_workers.latex import Deps, make_deps

from .conftest import PDF, SANDBOX_URL
from .worker import run_burst

GOOD = "\\documentclass{article}\n\\begin{document}\nHello, pipeline.\n\\end{document}\n"
BROKEN = "\\documentclass{article}\n\\begin{document}\nHello\n\\notacommand\n\\end{document}\n"


@pytest.fixture
def client(redis_url: str, config: WorkerConfig, tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'api.db'}",
        redis_url=redis_url,
        files_dir=config.files_dir,
    )
    with TestClient(create_app(settings)) as client:
        yield client


def compile_through_api(
    client: TestClient, config: WorkerConfig, deps: Deps, tex: str
) -> dict[str, object]:
    created = client.post("/compile-jobs", json={"files": {"main.tex": tex}})
    assert created.status_code == 202, created.text
    job_id = created.json()["id"]
    assert client.get(f"/compile-jobs/{job_id}").json()["status"] == "queued"

    asyncio.run(run_burst(config, deps))

    data: dict[str, object] = client.get(f"/compile-jobs/{job_id}").json()
    return data


def test_fake_sandbox(client: TestClient, config: WorkerConfig, deps: Deps) -> None:
    job = compile_through_api(client, config, deps, GOOD)

    assert job["status"] == "succeeded"
    pdf = client.get(str(job["pdf_url"]))
    assert pdf.status_code == 200
    assert pdf.content == PDF


@pytest.fixture
def real_deps(config: WorkerConfig) -> Deps:
    assert SANDBOX_URL is not None
    return make_deps(config.model_copy(update={"latex_sandbox_url": SANDBOX_URL}))


@pytest.mark.real_sandbox
def test_real_sandbox_compiles(client: TestClient, config: WorkerConfig, real_deps: Deps) -> None:
    job = compile_through_api(client, config, real_deps, GOOD)

    assert job["status"] == "succeeded", job
    pdf = client.get(str(job["pdf_url"]))
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")
    assert list((config.files_dir / "compiles").glob("*.pdf"))


@pytest.mark.real_sandbox
def test_real_sandbox_reports_errors(
    client: TestClient, config: WorkerConfig, real_deps: Deps
) -> None:
    job = compile_through_api(client, config, real_deps, BROKEN)

    assert job["status"] == "failed"
    error = job["error"]
    assert isinstance(error, dict)
    assert error["code"] == "compile_failed"
    assert error["errors"] == [
        {"file": "main.tex", "line": 4, "message": "Undefined control sequence"}
    ]
    assert "Undefined control sequence" in error["log"]
