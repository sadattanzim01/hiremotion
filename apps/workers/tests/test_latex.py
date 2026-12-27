import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2
import pytest
from arq import Retry
from hiremotion_api.latex.models import CompileFailed, CompileRequest, ErrorCode
from hiremotion_api.latex.queue import payload
from hiremotion_api.storage import LocalStorageProvider

from hiremotion_workers.latex import Deps, cleanup_compiles, compile_latex, pdf_key

from .conftest import PDF, VERSION, FakeSandbox, pdf_response

pytestmark = pytest.mark.anyio

TEX = "\\documentclass{article}\\begin{document}Hi\\end{document}"
BODY = {"main": "main.tex", "files": {"main.tex": TEX}}
PDF_TYPE = {"Content-Type": "application/pdf"}
VERSIONED = {"X-Sandbox-Version": VERSION}
FIXTURE = Path(__file__).parent / "fixtures" / "sandbox" / "undefined_command.json"


async def run(deps: Deps, body: dict[str, Any] = BODY, job_try: int = 1) -> dict[str, Any]:
    return await compile_latex({"deps": deps, "job_try": job_try, "job_id": "test"}, body)


def key_for(version: str = VERSION, body: dict[str, Any] = BODY) -> str:
    return pdf_key(version, CompileRequest.model_validate(body))


async def test_compiles_and_stores_the_pdf(
    deps: Deps, sandbox: FakeSandbox, storage: LocalStorageProvider
) -> None:
    result = await run(deps)

    assert result == {
        "status": "succeeded",
        "pdf_key": key_for(),
        "sandbox_version": VERSION,
        "cached": False,
    }
    assert result["pdf_key"].startswith("compiles/")
    assert await storage.get(result["pdf_key"]) == PDF
    assert sandbox.compiles == 1


async def test_result_holds_no_pdf_bytes(deps: Deps) -> None:
    result = await run(deps)
    assert "PDF-" not in json.dumps(result)


async def test_sends_the_request_body_to_the_sandbox(deps: Deps, sandbox: FakeSandbox) -> None:
    seen: list[Any] = []

    def compile_(request: httpx2.Request) -> httpx2.Response:
        seen.append(json.loads(request.content))
        return httpx2.Response(
            200,
            content=PDF,
            headers={"Content-Type": "application/pdf", "X-Sandbox-Version": VERSION},
        )

    sandbox.compile = compile_
    body = {"main": "main.tex", "files": {"main.tex": TEX, "a.png": {"base64": "iVBORw0K"}}}
    await run(deps, body)
    assert seen == [body]


async def test_same_sources_reuse_the_pdf(
    deps: Deps, sandbox: FakeSandbox, storage: LocalStorageProvider
) -> None:
    first = await run(deps)
    path = storage.path(first["pdf_key"])
    old = (datetime.now() - timedelta(hours=5)).timestamp()
    os.utime(path, (old, old))

    second = await run(deps)

    assert second["pdf_key"] == first["pdf_key"]
    assert second["cached"] is True
    assert sandbox.compiles == 1
    # Reuse resets the PDF's age for the cleanup.
    assert path.stat().st_mtime > old + 3600


async def test_a_new_sandbox_version_compiles_again(deps: Deps, sandbox: FakeSandbox) -> None:
    first = await run(deps)
    sandbox.version = "0.18.0+def"

    second = await run(deps)

    assert second["cached"] is False
    assert second["pdf_key"] != first["pdf_key"]
    assert second["pdf_key"] == key_for("0.18.0+def")
    assert sandbox.compiles == 2


async def test_key_uses_the_version_that_built_the_pdf(deps: Deps, sandbox: FakeSandbox) -> None:
    # The sandbox was upgraded between the health check and the compile.
    sandbox.compile = lambda _request: pdf_response("new")
    result = await run(deps)
    assert result["pdf_key"] == key_for("new")
    assert result["sandbox_version"] == "new"


def json_error(status: int, error: str, **extra: str) -> httpx2.Response:
    return httpx2.Response(status, json={"error": error, **extra})


async def test_compile_error_is_parsed(deps: Deps, sandbox: FakeSandbox) -> None:
    fixture = json.loads(FIXTURE.read_text())
    sandbox.compile = lambda _request: httpx2.Response(fixture["status"], json=fixture["body"])

    result = await run(deps, {"main": "main.tex", "files": fixture["files"]})

    failed = CompileFailed.model_validate(result)
    assert failed.error.code == ErrorCode.compile_failed
    assert failed.error.message == "LaTeX could not compile the document."
    assert [(e.file, e.line, e.message) for e in failed.error.errors] == [
        ("main.tex", 5, "Undefined control sequence")
    ]
    assert failed.error.log == fixture["body"]["log"]
    assert failed.error.output == fixture["body"]["output"]


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (json_error(422, "output_too_large", log="l", output="o"), ErrorCode.output_too_large),
        (json_error(504, "timeout", log="l", output="o"), ErrorCode.timeout),
        (json_error(413, "too_large", detail="too many files"), ErrorCode.too_large),
        (json_error(400, "bad_request", detail="invalid file path"), ErrorCode.internal),
        (json_error(500, "internal"), ErrorCode.internal),
        (httpx2.Response(502, text="<html>bad gateway</html>"), ErrorCode.internal),
        (httpx2.Response(200, json={"not": "a pdf"}), ErrorCode.internal),
        (
            httpx2.Response(200, content=PDF, headers={"Content-Type": "application/pdf"}),
            ErrorCode.internal,
        ),
    ],
)
async def test_sandbox_errors_become_clean_results(
    deps: Deps, sandbox: FakeSandbox, response: httpx2.Response, code: ErrorCode
) -> None:
    sandbox.compile = lambda _request: response

    failed = CompileFailed.model_validate(await run(deps))

    assert failed.error.code == code
    assert failed.error.message
    assert failed.error.errors == []


def raise_(exc: Exception) -> Any:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        raise exc

    return handler


@pytest.mark.parametrize(
    ("target", "handler", "code"),
    [
        ("compile", lambda _r: json_error(503, "busy"), ErrorCode.busy),
        ("compile", raise_(httpx2.ConnectError("refused")), ErrorCode.sandbox_unavailable),
        ("compile", raise_(httpx2.RemoteProtocolError("closed")), ErrorCode.sandbox_unavailable),
        ("health", raise_(httpx2.ConnectError("refused")), ErrorCode.sandbox_unavailable),
        ("health", lambda _r: httpx2.Response(503), ErrorCode.sandbox_unavailable),
    ],
)
async def test_busy_or_down_retries_then_fails_cleanly(
    deps: Deps, sandbox: FakeSandbox, target: str, handler: Any, code: ErrorCode
) -> None:
    setattr(sandbox, target, handler)

    for job_try in (1, 2):
        with pytest.raises(Retry):
            await run(deps, job_try=job_try)
    failed = CompileFailed.model_validate(await run(deps, job_try=3))

    assert failed.error.code == code


async def test_retry_waits_longer_each_time(deps: Deps, sandbox: FakeSandbox) -> None:
    deps = Deps(
        deps.config.model_copy(update={"latex_retry_seconds": 2}), deps.sandbox, deps.storage
    )
    sandbox.compile = lambda _r: json_error(503, "busy")

    with pytest.raises(Retry) as first:
        await run(deps, job_try=1)
    with pytest.raises(Retry) as second:
        await run(deps, job_try=2)

    assert first.value.defer_score == 2000
    assert second.value.defer_score == 4000


async def test_read_timeout_is_a_timeout_without_retry(deps: Deps, sandbox: FakeSandbox) -> None:
    sandbox.compile = raise_(httpx2.ReadTimeout("slow"))

    failed = CompileFailed.model_validate(await run(deps, job_try=1))

    assert failed.error.code == ErrorCode.timeout


async def test_invalid_job_body_is_an_internal_error(deps: Deps, sandbox: FakeSandbox) -> None:
    failed = CompileFailed.model_validate(await run(deps, {"files": {"../x.tex": "x"}}))
    assert failed.error.code == ErrorCode.internal
    assert sandbox.compiles == 0


async def test_crash_is_an_internal_error(
    deps: Deps, storage: LocalStorageProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(key: str, data: bytes) -> str:
        raise OSError("disk full")

    monkeypatch.setattr(storage, "put", broken)
    failed = CompileFailed.model_validate(await run(deps))
    assert failed.error.code == ErrorCode.internal
    assert failed.error.message == "The compile failed unexpectedly."


async def test_cleanup_deletes_only_old_compiles(deps: Deps, storage: LocalStorageProvider) -> None:
    for key in ("compiles/old.pdf", "compiles/new.pdf", "documents/old.pdf"):
        await storage.put(key, b"x")
    old = (datetime.now(UTC) - timedelta(hours=25)).timestamp()
    for key in ("compiles/old.pdf", "documents/old.pdf"):
        os.utime(storage.path(key), (old, old))

    assert await cleanup_compiles({"deps": deps}) == 1

    assert not await storage.exists("compiles/old.pdf")
    assert await storage.exists("compiles/new.pdf")
    assert await storage.exists("documents/old.pdf")


def test_payload_round_trip() -> None:
    assert payload(CompileRequest.model_validate(BODY)) == BODY
