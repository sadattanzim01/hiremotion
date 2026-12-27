import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from arq.constants import in_progress_key_prefix, job_key_prefix, result_key_prefix
from arq.jobs import serialize_result
from pydantic import ValidationError

from hiremotion_api.latex.models import (
    CompileFailed,
    CompileRequest,
    CompileSucceeded,
    ErrorCode,
)
from hiremotion_api.latex.queue import (
    QUEUE_NAME,
    ArqCompileQueue,
    QueueFullError,
    QueueUnavailableError,
    deserialize,
    payload,
    serialize,
)

TEX = "\\documentclass{article}\\begin{document}Hi\\end{document}"


def request(**files: Any) -> CompileRequest:
    return CompileRequest(files={"main.tex": TEX, **files})


def test_request_accepts_text_base64_and_folders() -> None:
    body = CompileRequest(
        main="src/main.tex",
        files={"src/main.tex": TEX, "src/img/photo.png": {"base64": "iVBORw0K"}},
    )
    assert payload(body) == {
        "main": "src/main.tex",
        "files": {"src/main.tex": TEX, "src/img/photo.png": {"base64": "iVBORw0K"}},
    }


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"files": {}}, "at least 1 item"),
        ({"files": {"../main.tex": TEX}, "main": "../main.tex"}, "invalid file path"),
        ({"files": {"main.tex": TEX, "/etc/passwd": "x"}}, "invalid file path"),
        ({"files": {"main.tex": TEX, "a/./b": "x"}}, "invalid file path"),
        ({"files": {"main.tex": TEX, "a b.tex": "x"}}, "invalid file path"),
        ({"files": {"main.tex": TEX, "a": "x", "a/b": "y"}}, "both a file and a folder"),
        ({"files": {"other.tex": TEX}}, "main must name a .tex file"),
        ({"files": {"main.txt": TEX}, "main": "main.txt"}, "main must name a .tex file"),
        ({"files": {"main.tex": TEX, "p.png": {"base64": "not base64!"}}}, "invalid base64"),
        ({"files": {"main.tex": TEX, "p.png": {"base64": "", "x": 1}}}, "Extra inputs"),
        ({"files": {"main.tex": TEX}, "shell_escape": True}, "Extra inputs"),
    ],
)
def test_request_rejects(body: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        CompileRequest.model_validate(body)


def test_json_round_trip() -> None:
    data = {"a": [1, "b"], "c": None}
    assert deserialize(serialize(data)) == data


@pytest.mark.anyio
async def test_unreachable_redis_is_unavailable() -> None:
    queue = ArqCompileQueue("redis://127.0.0.1:1/0", max_jobs=10)
    with pytest.raises(QueueUnavailableError):
        await queue.enqueue(uuid.uuid4(), request())
    with pytest.raises(QueueUnavailableError):
        await queue.get(uuid.uuid4())
    await queue.close()


@pytest.fixture
async def queue(redis_url: str) -> AsyncIterator[ArqCompileQueue]:
    queue = ArqCompileQueue(redis_url, max_jobs=2)
    yield queue
    await queue.close()


async def store_result(
    queue: ArqCompileQueue, job_id: uuid.UUID, success: bool, result: Any
) -> None:
    raw = serialize_result(
        "compile_latex",
        (),
        {},
        1,
        0,
        success,
        result,
        0,
        0,
        "ref",
        QUEUE_NAME,
        str(job_id),
        serializer=serialize,
    )
    assert raw is not None
    pool = await queue.pool()
    await pool.set(result_key_prefix + str(job_id), raw)
    await pool.zrem(QUEUE_NAME, str(job_id))


@pytest.mark.anyio
async def test_enqueue_stores_json(queue: ArqCompileQueue) -> None:
    job_id = uuid.uuid4()
    await queue.enqueue(job_id, request())

    pool = await queue.pool()
    raw = await pool.get(job_key_prefix + str(job_id))
    assert raw is not None
    assert deserialize(raw)["a"] == [payload(request())]
    job = await queue.get(job_id)
    assert job is not None
    assert job.status == "queued"


@pytest.mark.anyio
async def test_enqueue_over_the_cap_is_refused(queue: ArqCompileQueue) -> None:
    await queue.enqueue(uuid.uuid4(), request())
    await queue.enqueue(uuid.uuid4(), request())
    with pytest.raises(QueueFullError):
        await queue.enqueue(uuid.uuid4(), request())

    pool = await queue.pool()
    assert await pool.zcard(QUEUE_NAME) == 2


@pytest.mark.anyio
async def test_running_job(queue: ArqCompileQueue) -> None:
    job_id = uuid.uuid4()
    await queue.enqueue(job_id, request())
    pool = await queue.pool()
    await pool.set(in_progress_key_prefix + str(job_id), b"1")

    job = await queue.get(job_id)
    assert job is not None
    assert job.status == "running"


@pytest.mark.anyio
async def test_unknown_job(queue: ArqCompileQueue) -> None:
    assert await queue.get(uuid.uuid4()) is None


@pytest.mark.anyio
async def test_finished_jobs(queue: ArqCompileQueue) -> None:
    ok, failed = uuid.uuid4(), uuid.uuid4()
    succeeded = CompileSucceeded(pdf_key="compiles/a.pdf", sandbox_version="1+x")
    await store_result(queue, ok, True, succeeded.model_dump(mode="json"))
    error = {"status": "failed", "error": {"code": "timeout", "message": "Too slow."}}
    await store_result(queue, failed, True, error)

    job = await queue.get(ok)
    assert job is not None
    assert job.status == "succeeded"
    assert job.outcome == succeeded

    job = await queue.get(failed)
    assert job is not None
    assert job.status == "failed"
    assert isinstance(job.outcome, CompileFailed)
    assert job.outcome.error.code == ErrorCode.timeout


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("success", "result"),
    [
        (False, "unable to serialize result"),
        (True, {"status": "succeeded"}),
        (True, "not an outcome"),
    ],
)
async def test_bad_results_are_internal_errors(
    queue: ArqCompileQueue, success: bool, result: Any
) -> None:
    job_id = uuid.uuid4()
    await store_result(queue, job_id, success, result)

    job = await queue.get(job_id)
    assert job is not None
    assert job.status == "failed"
    assert isinstance(job.outcome, CompileFailed)
    assert job.outcome.error.code == ErrorCode.internal


@pytest.mark.anyio
async def test_unreadable_result_is_an_internal_error(queue: ArqCompileQueue) -> None:
    job_id = uuid.uuid4()
    pool = await queue.pool()
    await pool.set(result_key_prefix + str(job_id), b"\x80\x04not json")

    job = await queue.get(job_id)
    assert job is not None
    assert isinstance(job.outcome, CompileFailed)
    assert job.outcome.error.code == ErrorCode.internal
