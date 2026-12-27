import base64
import http.client
import json
import re
import time
import urllib.parse
from typing import Any

import pytest
from helpers import Compile, document, send


def test_health(base_url: str) -> None:
    response = send(f"{base_url}/health")
    assert response.status == 200
    data = response.json()
    assert data["status"] == "ok"
    assert re.fullmatch(r"\d+\.\d+\.\d+", data["tectonic"])
    assert re.fullmatch(r"[0-9a-f]{64}", data["bundle_digest"])
    assert data["version"] == f"{data['tectonic']}+{data['bundle_digest']}"


def test_compiles_a_pdf(base_url: str, compile_tex: Compile) -> None:
    response = compile_tex({"main.tex": document("Hello, sandbox.")})

    assert response.status == 200
    assert response.content_type == "application/pdf"
    assert response.body.startswith(b"%PDF-")
    assert response.job
    assert response.version == send(f"{base_url}/health").json()["version"]


def test_compiles_with_nested_and_base64_files(compile_tex: Compile) -> None:
    body = base64.b64encode(b"Body from a nested file.").decode()
    response = compile_tex(
        {
            # Paths resolve from the main file's folder.
            "src/main.tex": document("\\input{parts/body}"),
            "src/parts/body.tex": {"base64": body},
        },
        main="src/main.tex",
    )

    assert response.status == 200, response.text
    assert response.body.startswith(b"%PDF-")


def test_latex_error_returns_the_log(compile_tex: Compile) -> None:
    response = compile_tex({"main.tex": document("\\notacommand")})

    assert response.status == 422
    data = response.json()
    assert data["error"] == "compile_failed"
    assert "Undefined control sequence" in data["log"]


def test_uncached_package_fails_fast_without_network(
    compile_tex: Compile, limits: dict[str, int]
) -> None:
    # tikz is not in the warm-up documents, so it isn't cached.
    started = time.monotonic()
    response = compile_tex({"main.tex": document("x", preamble="\\usepackage{tikz}")})

    assert response.status == 422
    assert "tikz.sty" in response.text
    assert time.monotonic() - started < limits["timeout_seconds"]


def test_infinite_loop_times_out(compile_tex: Compile, limits: dict[str, int]) -> None:
    started = time.monotonic()
    response = compile_tex({"main.tex": document("\\def\\x{\\x}\\x")})

    assert response.status == 504
    assert response.json()["error"] == "timeout"
    assert time.monotonic() - started < limits["timeout_seconds"] + 10


def test_output_over_the_size_limit_fails(compile_tex: Compile, limits: dict[str, int]) -> None:
    line = "x" * 1000
    lines = limits["output_mb"] * 1100
    body = (
        "\\newwrite\\f\\newcount\\n\n"
        "\\immediate\\openout\\f=big.txt\n"
        f"\\loop\\immediate\\write\\f{{{line}}}\\advance\\n 1 \\ifnum\\n<{lines}\\repeat\n"
        "\\immediate\\closeout\\f\n"
        "Page.\n"
    )
    response = compile_tex({"main.tex": document(body)})

    assert response.status == 422
    assert response.json()["error"] == "output_too_large"


@pytest.mark.parametrize(
    "payload",
    [
        {"files": {"../main.tex": "x"}},
        {"files": {"/main.tex": "x"}, "main": "/main.tex"},
        {"files": {"a//main.tex": "x"}, "main": "a//main.tex"},
        {"files": {"a/./main.tex": "x"}, "main": "a/./main.tex"},
        {"files": {"bad name.tex": "x"}, "main": "bad name.tex"},
        {"files": {"main.tex": "x"}, "main": "other.tex"},
        {"files": {"main.txt": "x"}, "main": "main.txt"},
        {"files": {"main.tex": {"base64": "not base64!"}}},
        {"files": {"main.tex": 42}},
        {"files": {"main.tex": "x", "main.tex/inner.tex": "x"}},
        {"files": {}},
        {"main": "main.tex"},
        [],
    ],
)
def test_rejects_bad_requests(base_url: str, payload: Any) -> None:
    response = send(f"{base_url}/compile", json.dumps(payload).encode())

    assert response.status == 400, response.text
    assert response.json()["error"] == "bad_request"


def test_rejects_invalid_json(base_url: str) -> None:
    response = send(f"{base_url}/compile", b"{not json")
    assert response.status == 400


def test_rejects_too_many_files(compile_tex: Compile, limits: dict[str, int]) -> None:
    files = {f"f{i}.tex": "x" for i in range(limits["max_files"] + 1)}
    files["main.tex"] = document("x")

    response = compile_tex(files)

    assert response.status == 413


def test_rejects_an_oversized_body_without_reading_it(
    base_url: str, limits: dict[str, int]
) -> None:
    url = urllib.parse.urlsplit(base_url)
    conn = http.client.HTTPConnection(url.hostname or "", url.port, timeout=30)
    try:
        conn.putrequest("POST", "/compile")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str((limits["max_request_mb"] + 1) * 1024 * 1024))
        conn.endheaders()
        # No body is sent: the server must answer from the header alone.
        response = conn.getresponse()
        assert response.status == 413
        assert json.loads(response.read())["error"] == "too_large"
    finally:
        conn.close()


def test_unknown_path_is_404(base_url: str) -> None:
    assert send(f"{base_url}/nope").status == 404
