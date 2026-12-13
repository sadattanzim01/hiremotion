"""Integration tests against a running sandbox container. Run them with run-tests.sh.

SANDBOX_URL points at the sandbox. SANDBOX_WORKDIR is its job volume mounted read-only,
so tests can check side effects on disk (the sandbox runs with SANDBOX_KEEP_WORKDIRS=1).
"""

import json
import os
import uuid
from pathlib import Path
from typing import Any

import pytest
from helpers import Compile, Response, send


def required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        pytest.exit(f"{name} is not set; run the tests with docker/latex-sandbox/run-tests.sh")
    return value


@pytest.fixture(scope="session")
def base_url() -> str:
    return required_env("SANDBOX_URL").rstrip("/")


@pytest.fixture(scope="session")
def workdir() -> Path:
    return Path(required_env("SANDBOX_WORKDIR"))


@pytest.fixture(scope="session")
def limits() -> dict[str, int]:
    return {
        "timeout_seconds": int(required_env("SANDBOX_TIMEOUT_SECONDS")),
        "max_request_mb": int(required_env("SANDBOX_MAX_REQUEST_MB")),
        "output_mb": int(required_env("SANDBOX_OUTPUT_MB")),
        "max_files": int(required_env("SANDBOX_MAX_FILES")),
    }


@pytest.fixture
def compile_tex(base_url: str) -> Compile:
    def run(files: dict[str, Any], main: str = "main.tex") -> Response:
        return send(f"{base_url}/compile", json.dumps({"main": main, "files": files}).encode())

    return run


@pytest.fixture
def token() -> str:
    # Unique per test, so a file found on disk can only come from this test.
    return uuid.uuid4().hex
