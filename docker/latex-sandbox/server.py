"""Tectonic compile server for the LaTeX sandbox.

Each compile runs Tectonic with --untrusted and --only-cached, chrooted into a jail
that holds only the binary, the read-only package cache and the job's own directory.
It runs as a per-slot uid with no groups or capabilities, under rlimits and a timeout.
Standard library only, so the trusted code stays small.
"""

import base64
import binascii
import json
import logging
import os
import queue
import re
import secrets
import shutil
import signal
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from typing import Any

log = logging.getLogger("latex-sandbox")

MIB = 1024 * 1024
# One path segment: letters, digits, dot, dash, underscore. "." and ".." are rejected separately.
SEGMENT = re.compile(r"^[A-Za-z0-9._-]{1,100}$")


def env_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


@dataclass(frozen=True)
class Config:
    host: str
    port: int
    jail: Path
    bundle_url: str
    tectonic_version: str
    bundle_digest: str
    timeout_seconds: int
    cpu_seconds: int
    memory_mb: int
    output_mb: int
    max_request_mb: int
    max_files: int
    concurrency: int
    queue_seconds: int
    uid_base: int
    log_tail_chars: int
    keep_workdirs: bool

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            host=os.environ.get("SANDBOX_HOST", "0.0.0.0"),
            port=env_int("SANDBOX_PORT", 8080),
            jail=Path(os.environ.get("SANDBOX_JAIL", "/jail")),
            bundle_url=os.environ["TECTONIC_BUNDLE_URL"],
            tectonic_version=os.environ["TECTONIC_VERSION"],
            bundle_digest=os.environ["TECTONIC_BUNDLE_DIGEST"],
            timeout_seconds=env_int("SANDBOX_TIMEOUT_SECONDS", 30),
            cpu_seconds=env_int("SANDBOX_CPU_SECONDS", 20),
            memory_mb=env_int("SANDBOX_MEMORY_MB", 1024),
            output_mb=env_int("SANDBOX_OUTPUT_MB", 32),
            max_request_mb=env_int("SANDBOX_MAX_REQUEST_MB", 16),
            max_files=env_int("SANDBOX_MAX_FILES", 100),
            concurrency=env_int("SANDBOX_CONCURRENCY", 2),
            queue_seconds=env_int("SANDBOX_QUEUE_SECONDS", 10),
            uid_base=env_int("SANDBOX_UID_BASE", 20000),
            log_tail_chars=env_int("SANDBOX_LOG_TAIL_CHARS", 20000),
            # For tests and debugging only: keeps job directories after the compile.
            keep_workdirs=os.environ.get("SANDBOX_KEEP_WORKDIRS") == "1",
        )

    @property
    def work_root(self) -> Path:
        return self.jail / "work"

    @property
    def version(self) -> str:
        # Changes whenever compile output can: callers use it in cache keys.
        return f"{self.tectonic_version}+{self.bundle_digest}"


class RequestError(Exception):
    def __init__(self, status: HTTPStatus, error: str, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.error = error
        self.detail = detail


@dataclass(frozen=True)
class CompileRequest:
    main: str
    files: dict[str, bytes]


def bad_request(detail: str) -> RequestError:
    return RequestError(HTTPStatus.BAD_REQUEST, "bad_request", detail)


def check_path(path: Any) -> str:
    if not isinstance(path, str) or not path or len(path) > 255:
        raise bad_request(f"invalid file path: {path!r}")
    parts = path.split("/")
    for part in parts:
        if part in (".", "..") or not SEGMENT.match(part):
            raise bad_request(f"invalid file path: {path!r}")
    return path


def decode_file(path: str, value: Any) -> bytes:
    if isinstance(value, str):
        return value.encode()
    if isinstance(value, dict) and set(value) == {"base64"} and isinstance(value["base64"], str):
        try:
            return base64.b64decode(value["base64"], validate=True)
        except binascii.Error as exc:
            raise bad_request(f"invalid base64 in {path!r}") from exc
    raise bad_request(f"file {path!r} must be a string or {{base64: string}}")


def parse_request(body: bytes, config: Config) -> CompileRequest:
    try:
        data = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise bad_request("body must be JSON") from exc
    if not isinstance(data, dict):
        raise bad_request("body must be a JSON object")
    raw_files = data.get("files")
    if not isinstance(raw_files, dict) or not raw_files:
        raise bad_request("files must be a non-empty object")
    if len(raw_files) > config.max_files:
        raise RequestError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "too_large", "too many files")
    files = {check_path(path): decode_file(path, value) for path, value in raw_files.items()}
    # A file and a folder of the same name cannot both exist.
    for path in files:
        for parent in PurePosixPath(path).parents:
            if str(parent) in files:
                raise bad_request(f"{str(parent)!r} is both a file and a folder")
    main = check_path(data.get("main", "main.tex"))
    if main not in files or not main.endswith(".tex"):
        raise bad_request("main must name a .tex file in files")
    return CompileRequest(main=main, files=files)


@dataclass(frozen=True)
class CompileResult:
    pdf: bytes | None
    status: HTTPStatus
    error: str | None
    log: str
    output: str
    job: str


class Sandbox:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.slots: queue.Queue[int] = queue.Queue()
        for slot in range(config.concurrency):
            self.slots.put(slot)
        # Nobody but root may create entries next to the job directories.
        config.work_root.mkdir(exist_ok=True)
        os.chown(config.work_root, 0, 0)
        os.chmod(config.work_root, 0o755)

    @contextmanager
    def slot(self) -> Iterator[int]:
        try:
            slot = self.slots.get(timeout=self.config.queue_seconds)
        except queue.Empty:
            raise RequestError(
                HTTPStatus.SERVICE_UNAVAILABLE, "busy", "all compile slots are busy"
            ) from None
        try:
            yield slot
        finally:
            self.slots.put(slot)

    def compile(self, request: CompileRequest) -> CompileResult:
        with self.slot() as slot:
            job = secrets.token_hex(12)
            workdir = self.config.work_root / job
            try:
                self.prepare(workdir, request.files, uid=self.config.uid_base + slot)
                return self.run(workdir, job, request.main, uid=self.config.uid_base + slot)
            finally:
                if self.config.keep_workdirs and workdir.exists():
                    # Back to root only, so later jobs on the same slot uid can't read it.
                    os.chown(workdir, 0, 0)
                    os.chmod(workdir, 0o700)
                else:
                    shutil.rmtree(workdir, ignore_errors=True)

    def prepare(self, workdir: Path, files: dict[str, bytes], uid: int) -> None:
        workdir.mkdir(mode=0o700)
        for path, content in files.items():
            target = workdir / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        # Writable by the slot's uid; group root lets the server read and clean up.
        # Other slots' uids can't enter it.
        os.chmod(workdir, 0o770)
        os.chown(workdir, uid, 0)

    def command(self, job: str, main: str, uid: int) -> list[str]:
        c = self.config
        inside = f"/work/{job}"
        return [
            "/usr/bin/prlimit",
            f"--as={c.memory_mb * MIB}",
            # Hard limit a second later, so SIGXCPU (reported as a timeout) comes first.
            f"--cpu={c.cpu_seconds}:{c.cpu_seconds + 1}",
            f"--fsize={c.output_mb * MIB}",
            "--nofile=256",
            "--nproc=64",
            "--core=0",
            "--",
            "/usr/sbin/chroot",
            f"--userspec={uid}:{uid}",
            "--groups=",
            str(c.jail),
            "/bin/tectonic",
            "--untrusted",
            "--only-cached",
            f"--bundle={c.bundle_url}",
            "--keep-logs",
            "--chatter=minimal",
            f"--outdir={inside}",
            f"{inside}/{main}",
        ]

    def run(self, workdir: Path, job: str, main: str, uid: int) -> CompileResult:
        env = {
            "HOME": f"/work/{job}",
            "TECTONIC_CACHE_DIR": "/cache",
            "TECTONIC_UNTRUSTED_MODE": "1",
            "PATH": "/bin",
        }
        stem = PurePosixPath(main).stem
        try:
            proc = subprocess.run(
                self.command(job, main, uid),
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=self.config.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            output = (exc.stderr or b"").decode(errors="replace")
            return self.failure(workdir, stem, job, HTTPStatus.GATEWAY_TIMEOUT, "timeout", output)

        output = proc.stderr.decode(errors="replace")
        pdf_path = workdir / f"{stem}.pdf"
        if proc.returncode == 0 and pdf_path.is_file():
            return CompileResult(
                pdf=pdf_path.read_bytes(),
                status=HTTPStatus.OK,
                error=None,
                log=self.read_log(workdir, stem),
                output=self.tail(output),
                job=job,
            )
        if proc.returncode == -signal.SIGXCPU:
            return self.failure(workdir, stem, job, HTTPStatus.GATEWAY_TIMEOUT, "timeout", output)
        if proc.returncode == -signal.SIGXFSZ:
            return self.failure(
                workdir, stem, job, HTTPStatus.UNPROCESSABLE_ENTITY, "output_too_large", output
            )
        if proc.returncode < 0:
            output += f"\nTectonic was stopped by signal {-proc.returncode}."
        return self.failure(
            workdir, stem, job, HTTPStatus.UNPROCESSABLE_ENTITY, "compile_failed", output
        )

    def failure(
        self, workdir: Path, stem: str, job: str, status: HTTPStatus, error: str, output: str
    ) -> CompileResult:
        return CompileResult(
            pdf=None,
            status=status,
            error=error,
            log=self.read_log(workdir, stem),
            output=self.tail(output),
            job=job,
        )

    def read_log(self, workdir: Path, stem: str) -> str:
        path = workdir / f"{stem}.log"
        if not path.is_file():
            return ""
        return self.tail(path.read_bytes().decode(errors="replace"))

    def tail(self, text: str) -> str:
        return text[-self.config.log_tail_chars :]


class Handler(BaseHTTPRequestHandler):
    server: "SandboxServer"
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        if self.path == "/health":
            config = self.server.sandbox.config
            self.send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "version": config.version,
                    "tectonic": config.tectonic_version,
                    "bundle_digest": config.bundle_digest,
                },
            )
        else:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_POST(self) -> None:
        if self.path != "/compile":
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return
        config = self.server.sandbox.config
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.close_connection = True
            self.send_json(HTTPStatus.LENGTH_REQUIRED, {"error": "length_required"})
            return
        if length > config.max_request_mb * MIB:
            # Don't read the body; drop the connection after answering.
            self.close_connection = True
            self.send_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"error": "too_large", "detail": f"request is over {config.max_request_mb} MiB"},
            )
            return
        body = self.rfile.read(length)
        try:
            result = self.server.sandbox.compile(parse_request(body, config))
        except RequestError as exc:
            self.send_json(exc.status, {"error": exc.error, "detail": exc.detail})
            return
        except Exception:
            log.exception("compile crashed")
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal"})
            return
        if result.pdf is not None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(len(result.pdf)))
            self.send_header("X-Sandbox-Job", result.job)
            self.send_header("X-Sandbox-Version", self.server.sandbox.config.version)
            self.end_headers()
            self.wfile.write(result.pdf)
        else:
            self.send_json(
                result.status,
                {"error": result.error, "log": result.log, "output": result.output},
                job=result.job,
            )

    def send_json(
        self, status: HTTPStatus, payload: dict[str, Any], job: str | None = None
    ) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if job:
            self.send_header("X-Sandbox-Job", job)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        log.info("%s %s", self.address_string(), format % args)


class SandboxServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, sandbox: Sandbox) -> None:
        super().__init__((sandbox.config.host, sandbox.config.port), Handler)
        self.sandbox = sandbox


def main() -> None:
    logging.basicConfig(level=os.environ.get("SANDBOX_LOG_LEVEL", "INFO"))
    config = Config.from_env()
    server = SandboxServer(Sandbox(config))
    log.info("listening on %s:%s", config.host, config.port)
    server.serve_forever()


if __name__ == "__main__":
    main()
