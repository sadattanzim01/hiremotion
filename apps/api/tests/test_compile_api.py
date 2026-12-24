import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import anyio
import pytest
from fastapi.testclient import TestClient

from hiremotion_api.config import Settings
from hiremotion_api.latex.models import (
    CompileError,
    CompileFailed,
    CompileRequest,
    CompileSucceeded,
    ErrorCode,
    LatexError,
)
from hiremotion_api.latex.queue import CompileJob, QueueFullError, QueueUnavailableError
from hiremotion_api.main import create_app
from hiremotion_api.routes.compile_jobs import get_compile_queue
from hiremotion_api.storage import LocalStorageProvider

TEX = "\\documentclass{article}\\begin{document}Hi\\end{document}"
BODY = {"main": "main.tex", "files": {"main.tex": TEX}}


class FakeQueue:
    def __init__(self) -> None:
        self.enqueued: dict[uuid.UUID, CompileRequest] = {}
        self.jobs: dict[uuid.UUID, CompileJob] = {}
        self.error: Exception | None = None

    async def enqueue(self, job_id: uuid.UUID, request: CompileRequest) -> None:
        if self.error:
            raise self.error
        self.enqueued[job_id] = request

    async def get(self, job_id: uuid.UUID) -> CompileJob | None:
        if self.error:
            raise self.error
        return self.jobs.get(job_id)

    async def close(self) -> None:
        pass


@pytest.fixture
def queue() -> FakeQueue:
    return FakeQueue()


def make_client(settings: Settings, queue: FakeQueue) -> Iterator[TestClient]:
    app = create_app(settings)
    app.dependency_overrides[get_compile_queue] = lambda: queue
    with TestClient(app) as client:
        yield client


@pytest.fixture
def client(settings: Settings, queue: FakeQueue) -> Iterator[TestClient]:
    yield from make_client(settings, queue)


@pytest.fixture
def storage(settings: Settings) -> LocalStorageProvider:
    return LocalStorageProvider(settings.files_dir)


def store(storage: LocalStorageProvider, key: str, data: bytes) -> None:
    anyio.run(storage.put, key, data)


def test_create_queues_a_job(client: TestClient, queue: FakeQueue) -> None:
    response = client.post("/compile-jobs", json=BODY)

    assert response.status_code == 202
    data = response.json()
    job_id = uuid.UUID(data["id"])
    assert job_id.version == 4
    assert data == {"id": str(job_id), "status": "queued", "error": None, "pdf_url": None}
    assert queue.enqueued[job_id].model_dump(mode="json") == BODY


def test_each_job_gets_a_new_id(client: TestClient) -> None:
    ids = {client.post("/compile-jobs", json=BODY).json()["id"] for _ in range(3)}
    assert len(ids) == 3


def test_invalid_request_is_not_queued(client: TestClient, queue: FakeQueue) -> None:
    response = client.post("/compile-jobs", json={"files": {"../main.tex": TEX}})
    assert response.status_code == 422
    assert queue.enqueued == {}


@pytest.mark.parametrize(
    ("files", "detail"),
    [
        ({f"f{n}.tex": "x" for n in range(3)}, "too many files: the limit is 3"),
        ({"big.tex": "x" * (1024 * 1024)}, "files are over the 1 MiB limit"),
    ],
)
def test_over_the_limits(
    tmp_path: Path, queue: FakeQueue, files: dict[str, Any], detail: str
) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        files_dir=tmp_path / "files",
        compile_max_files=3,
        compile_max_request_mb=1,
    )
    for client in make_client(settings, queue):
        response = client.post("/compile-jobs", json={"files": {"main.tex": TEX, **files}})
    assert response.status_code == 413
    assert response.json() == {"detail": detail}
    assert queue.enqueued == {}


@pytest.mark.parametrize(
    ("error", "detail"),
    [(QueueFullError(), "queue_full"), (QueueUnavailableError(), "queue_unavailable")],
)
def test_queue_errors(client: TestClient, queue: FakeQueue, error: Exception, detail: str) -> None:
    queue.error = error
    response = client.post("/compile-jobs", json=BODY)
    assert response.status_code == 503
    assert response.json() == {"detail": detail}


def test_without_redis_the_api_still_runs(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        redis_url="redis://127.0.0.1:1/0",
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").status_code == 200
        response = client.post("/compile-jobs", json=BODY)
        assert response.status_code == 503
        assert response.json() == {"detail": "queue_unavailable"}
        assert client.get(f"/compile-jobs/{uuid.uuid4()}").status_code == 503


def test_read_states(client: TestClient, queue: FakeQueue) -> None:
    queued, running, done, failed = (uuid.uuid4() for _ in range(4))
    error = CompileError(
        code=ErrorCode.compile_failed,
        message="LaTeX could not compile the document.",
        errors=[LatexError(file="main.tex", line=5, message="Undefined control sequence")],
        log="log",
        output="output",
    )
    queue.jobs = {
        queued: CompileJob("queued"),
        running: CompileJob("running"),
        done: CompileJob(
            "succeeded", CompileSucceeded(pdf_key="compiles/a.pdf", sandbox_version="v")
        ),
        failed: CompileJob("failed", CompileFailed(error=error)),
    }

    assert client.get(f"/compile-jobs/{queued}").json()["status"] == "queued"
    assert client.get(f"/compile-jobs/{running}").json()["status"] == "running"
    assert client.get(f"/compile-jobs/{done}").json() == {
        "id": str(done),
        "status": "succeeded",
        "error": None,
        "pdf_url": f"/compile-jobs/{done}/pdf",
    }
    assert client.get(f"/compile-jobs/{failed}").json() == {
        "id": str(failed),
        "status": "failed",
        "error": error.model_dump(mode="json"),
        "pdf_url": None,
    }


def test_read_unknown_job(client: TestClient) -> None:
    assert client.get(f"/compile-jobs/{uuid.uuid4()}").status_code == 404
    assert client.get("/compile-jobs/not-a-uuid").status_code == 422


def test_pdf(client: TestClient, queue: FakeQueue, storage: LocalStorageProvider) -> None:
    job_id = uuid.uuid4()
    store(storage, "compiles/a.pdf", b"%PDF-1.5")
    queue.jobs[job_id] = CompileJob(
        "succeeded", CompileSucceeded(pdf_key="compiles/a.pdf", sandbox_version="v")
    )

    response = client.get(f"/compile-jobs/{job_id}/pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == b"%PDF-1.5"


def test_pdf_only_for_succeeded_jobs(client: TestClient, queue: FakeQueue) -> None:
    running, failed = uuid.uuid4(), uuid.uuid4()
    queue.jobs[running] = CompileJob("running")
    error = CompileError(code=ErrorCode.timeout, message="Too slow.")
    queue.jobs[failed] = CompileJob("failed", CompileFailed(error=error))

    for job_id in (running, failed, uuid.uuid4()):
        assert client.get(f"/compile-jobs/{job_id}/pdf").status_code == 404


def test_pdf_deleted_by_cleanup(client: TestClient, queue: FakeQueue) -> None:
    job_id = uuid.uuid4()
    queue.jobs[job_id] = CompileJob(
        "succeeded", CompileSucceeded(pdf_key="compiles/gone.pdf", sandbox_version="v")
    )
    response = client.get(f"/compile-jobs/{job_id}/pdf")
    assert response.status_code == 404
    assert response.json() == {"detail": "PDF has expired"}


@pytest.mark.parametrize("key", ["documents/secret.pdf", "compiles/../documents/secret.pdf"])
def test_pdf_never_served_outside_compiles(
    client: TestClient, queue: FakeQueue, storage: LocalStorageProvider, key: str
) -> None:
    store(storage, "documents/secret.pdf", b"%PDF-secret")
    job_id = uuid.uuid4()
    queue.jobs[job_id] = CompileJob("succeeded", CompileSucceeded(pdf_key=key, sandbox_version="v"))

    response = client.get(f"/compile-jobs/{job_id}/pdf")

    assert response.status_code == 404
    assert b"secret" not in response.content


def test_queue_cap_with_redis(redis_url: str, tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        redis_url=redis_url,
        compile_queue_max=2,
    )
    with TestClient(create_app(settings)) as client:
        first = client.post("/compile-jobs", json=BODY)
        second = client.post("/compile-jobs", json=BODY)
        third = client.post("/compile-jobs", json=BODY)
        assert [first.status_code, second.status_code, third.status_code] == [202, 202, 503]
        assert third.json() == {"detail": "queue_full"}
        assert client.get(f"/compile-jobs/{first.json()['id']}").json()["status"] == "queued"
