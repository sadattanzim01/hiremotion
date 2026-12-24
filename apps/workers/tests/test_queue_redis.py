import logging
import uuid
from collections.abc import AsyncIterator
from itertools import count

import httpx2
import pytest
from hiremotion_api.latex.models import CompileRequest, CompileSucceeded
from hiremotion_api.latex.queue import ArqCompileQueue
from hiremotion_api.storage import LocalStorageProvider

from hiremotion_workers.config import WorkerConfig
from hiremotion_workers.latex import Deps

from .conftest import PDF, FakeSandbox, pdf_response
from .worker import run_burst

pytestmark = pytest.mark.anyio

REQUEST = CompileRequest(
    files={"main.tex": "\\documentclass{article}\\begin{document}Hi\\end{document}"}
)


@pytest.fixture
async def queue(redis_url: str) -> AsyncIterator[ArqCompileQueue]:
    queue = ArqCompileQueue(redis_url, max_jobs=10)
    yield queue
    await queue.close()


async def test_worker_runs_a_queued_job(
    queue: ArqCompileQueue, config: WorkerConfig, deps: Deps, storage: LocalStorageProvider
) -> None:
    job_id = uuid.uuid4()
    await queue.enqueue(job_id, REQUEST)

    await run_burst(config, deps)

    job = await queue.get(job_id)
    assert job is not None
    assert job.status == "succeeded"
    assert isinstance(job.outcome, CompileSucceeded)
    assert await storage.get(job.outcome.pdf_key) == PDF


async def test_busy_sandbox_is_retried(
    queue: ArqCompileQueue, config: WorkerConfig, deps: Deps, sandbox: FakeSandbox
) -> None:
    calls = count()

    def busy_once(_request: httpx2.Request) -> httpx2.Response:
        if next(calls) == 0:
            return httpx2.Response(503, json={"error": "busy"})
        return pdf_response()

    sandbox.compile = busy_once
    job_id = uuid.uuid4()
    await queue.enqueue(job_id, REQUEST)

    await run_burst(config, deps)

    job = await queue.get(job_id)
    assert job is not None
    assert job.status == "succeeded"
    assert sandbox.compiles == 2


async def test_logs_hold_no_sources(
    queue: ArqCompileQueue,
    config: WorkerConfig,
    deps: Deps,
    sandbox: FakeSandbox,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "Private résumé line"
    sandbox.compile = lambda _request: httpx2.Response(
        422, json={"error": "compile_failed", "log": secret, "output": secret}
    )
    # arq cuts what it logs at about 80 characters, so the secret goes first.
    request = CompileRequest(files={"main.tex": f"{secret}\\documentclass{{article}}"})
    await queue.enqueue(uuid.uuid4(), request)

    with caplog.at_level(logging.DEBUG):
        await run_burst(config, deps)

    assert "compile_latex" in caplog.text
    assert secret not in caplog.text
    assert "compile_failed" not in caplog.text
