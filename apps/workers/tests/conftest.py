import os
from collections.abc import Callable
from pathlib import Path

import httpx2
import pytest
import redis
from hiremotion_api.storage import LocalStorageProvider

from hiremotion_workers.config import WorkerConfig
from hiremotion_workers.latex import Deps
from hiremotion_workers.sandbox import SandboxClient

# Optional services. The Redis database is wiped.
REDIS_URL = os.environ.get("TEST_REDIS_URL")
SANDBOX_URL = os.environ.get("TEST_LATEX_SANDBOX_URL")
IN_CI = os.environ.get("CI", "").lower() in ("true", "1")

VERSION = "0.17.0+abc"
PDF = b"%PDF-1.5 test"

Handler = Callable[[httpx2.Request], httpx2.Response]


def pytest_runtest_setup(item: pytest.Item) -> None:
    # In CI a missing service must fail these tests, not quietly skip them.
    if item.get_closest_marker("real_sandbox") is None:
        return
    missing = [
        name
        for name, value in (("TEST_REDIS_URL", REDIS_URL), ("TEST_LATEX_SANDBOX_URL", SANDBOX_URL))
        if value is None
    ]
    if not missing:
        return
    reason = f"{', '.join(missing)} not set"
    if IN_CI:
        pytest.fail(f"{reason}; real-sandbox tests must run in CI", pytrace=False)
    pytest.skip(reason)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def config(tmp_path: Path) -> WorkerConfig:
    return WorkerConfig(
        _env_file=None,
        files_dir=tmp_path / "files",
        latex_max_tries=3,
        latex_retry_seconds=0,
        redis_url=REDIS_URL or "redis://localhost:6379/0",
    )


@pytest.fixture
def storage(config: WorkerConfig) -> LocalStorageProvider:
    return LocalStorageProvider(config.files_dir)


def pdf_response(version: str = VERSION) -> httpx2.Response:
    return httpx2.Response(
        200,
        content=PDF,
        headers={"Content-Type": "application/pdf", "X-Sandbox-Version": version},
    )


def health_response(version: str = VERSION) -> httpx2.Response:
    return httpx2.Response(200, json={"status": "ok", "version": version})


class FakeSandbox:
    """Answers /health with a version and /compile with whatever the test sets."""

    def __init__(self) -> None:
        self.version = VERSION
        self.compile: Handler = lambda _request: pdf_response(self.version)
        self.health: Handler = lambda _request: health_response(self.version)
        self.compiles = 0

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/health":
            return self.health(request)
        self.compiles += 1
        return self.compile(request)


@pytest.fixture
def sandbox() -> FakeSandbox:
    return FakeSandbox()


@pytest.fixture
def deps(config: WorkerConfig, sandbox: FakeSandbox, storage: LocalStorageProvider) -> Deps:
    http = httpx2.AsyncClient(base_url="http://sandbox", transport=httpx2.MockTransport(sandbox))
    return Deps(config=config, sandbox=SandboxClient(http), storage=storage)


@pytest.fixture
def redis_url() -> str:
    if REDIS_URL is None:
        pytest.skip("TEST_REDIS_URL is not set")
    client = redis.Redis.from_url(REDIS_URL)
    client.flushdb()
    client.close()
    return REDIS_URL
