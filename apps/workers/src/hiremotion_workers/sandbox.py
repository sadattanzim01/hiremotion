"""HTTP client for the LaTeX sandbox. See docker/latex-sandbox/README.md for its API."""

import logging
from dataclasses import dataclass
from typing import Any

import httpx2
from hiremotion_api.latex.models import ErrorCode

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CompiledPdf:
    pdf: bytes
    version: str


class SandboxError(Exception):
    def __init__(self, code: ErrorCode, log: str = "", output: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.log = log
        self.output = output

    @property
    def retryable(self) -> bool:
        return self.code in (ErrorCode.busy, ErrorCode.sandbox_unavailable)


# Sandbox error names that are the user's to fix, and pass through as they are.
USER_ERRORS = {
    "compile_failed": ErrorCode.compile_failed,
    "output_too_large": ErrorCode.output_too_large,
    "timeout": ErrorCode.timeout,
    "too_large": ErrorCode.too_large,
    "busy": ErrorCode.busy,
}


class SandboxClient:
    def __init__(self, http: httpx2.AsyncClient) -> None:
        self.http = http

    @classmethod
    def create(cls, base_url: str, timeout: float) -> "SandboxClient":
        return cls(httpx2.AsyncClient(base_url=base_url, timeout=timeout))

    async def version(self) -> str:
        try:
            response = await self.http.get("/health")
        except httpx2.TransportError as exc:
            log.warning("sandbox unreachable: %r", exc)
            raise SandboxError(ErrorCode.sandbox_unavailable) from exc
        if response.status_code != 200:
            log.warning("sandbox health returned %s", response.status_code)
            raise SandboxError(ErrorCode.sandbox_unavailable)
        version = json_body(response).get("version")
        if not isinstance(version, str) or not version:
            log.error("sandbox health has no version: %r", response.text[:500])
            raise SandboxError(ErrorCode.internal)
        return version

    async def compile(self, body: dict[str, Any]) -> CompiledPdf:
        try:
            response = await self.http.post("/compile", json=body)
        except (httpx2.ConnectError, httpx2.ConnectTimeout) as exc:
            log.warning("sandbox unreachable: %r", exc)
            raise SandboxError(ErrorCode.sandbox_unavailable) from exc
        except httpx2.TimeoutException as exc:
            # The sandbox stops a compile at its own limit, so this one hung past it.
            log.warning("sandbox did not answer in time: %r", exc)
            raise SandboxError(ErrorCode.timeout) from exc
        except httpx2.TransportError as exc:
            log.warning("sandbox connection failed: %r", exc)
            raise SandboxError(ErrorCode.sandbox_unavailable) from exc

        if response.status_code == 200:
            version = response.headers.get("X-Sandbox-Version")
            content_type = response.headers.get("Content-Type", "")
            if content_type == "application/pdf" and response.content[:5] == b"%PDF-" and version:
                return CompiledPdf(response.content, version)
            log.error("sandbox sent an invalid PDF response (%s)", content_type)
            raise SandboxError(ErrorCode.internal)

        data = json_body(response)
        code = USER_ERRORS.get(str(data.get("error")))
        if code is None:
            # bad_request and internal mean a bug on our side, not the user's.
            log.error("sandbox returned %s: %r", response.status_code, response.text[:2000])
            raise SandboxError(ErrorCode.internal)
        raise SandboxError(code, log=str(data.get("log", "")), output=str(data.get("output", "")))

    async def close(self) -> None:
        await self.http.aclose()


def json_body(response: httpx2.Response) -> dict[str, Any]:
    try:
        data = response.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}
