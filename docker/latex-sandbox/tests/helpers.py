import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Response:
    status: int
    content_type: str
    job: str | None
    body: bytes
    version: str | None = None

    def json(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.body)
        return data

    @property
    def text(self) -> str:
        return self.body.decode(errors="replace")


def send(url: str, data: bytes | None = None) -> Response:
    request = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=120) as resp:
            return Response(
                resp.status,
                resp.headers["Content-Type"],
                resp.headers["X-Sandbox-Job"],
                resp.read(),
                resp.headers["X-Sandbox-Version"],
            )
    except urllib.error.HTTPError as err:
        return Response(
            err.code, err.headers["Content-Type"], err.headers["X-Sandbox-Job"], err.read()
        )


Compile = Callable[..., Response]


def document(body: str, preamble: str = "") -> str:
    return (
        f"\\documentclass{{article}}\n{preamble}\n\\begin{{document}}\n{body}\n\\end{{document}}\n"
    )


def files_named(root: Path, fragment: str) -> list[Path]:
    return [path for path in root.rglob("*") if fragment in path.name]
