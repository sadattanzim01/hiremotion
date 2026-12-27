"""The LaTeX worker: compiles in the sandbox and stores the PDF."""

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from arq import Retry, cron, func
from hiremotion_api.latex.models import (
    COMPILES_PREFIX,
    CompileError,
    CompileFailed,
    CompileOutcome,
    CompileRequest,
    CompileSucceeded,
    ErrorCode,
)
from hiremotion_api.latex.queue import (
    COMPILE_TASK,
    QUEUE_NAME,
    deserialize,
    internal_failure,
    payload,
    redis_settings,
    serialize,
)
from hiremotion_api.storage import KeyNotFoundError, StorageProvider, make_storage
from pydantic import ValidationError

from hiremotion_workers.config import WorkerConfig
from hiremotion_workers.latex_log import parse_errors
from hiremotion_workers.sandbox import SandboxClient, SandboxError

log = logging.getLogger(__name__)

MESSAGES = {
    ErrorCode.compile_failed: "LaTeX could not compile the document.",
    ErrorCode.timeout: "The compile ran too long and was stopped. Check for an endless loop.",
    ErrorCode.output_too_large: "The compile wrote more output than the sandbox allows.",
    ErrorCode.too_large: "The files are larger than the sandbox accepts.",
    ErrorCode.busy: "The LaTeX compiler is busy. Try again in a moment.",
    ErrorCode.sandbox_unavailable: "The LaTeX service is not running.",
    ErrorCode.internal: "The compile failed unexpectedly.",
}


@dataclass(frozen=True)
class Deps:
    config: WorkerConfig
    sandbox: SandboxClient
    storage: StorageProvider


def pdf_key(sandbox_version: str, request: CompileRequest) -> str:
    """Same sources on the same sandbox give the same key, so the PDF can be reused."""
    source = json.dumps(payload(request), sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(f"{sandbox_version}\n{source}".encode()).hexdigest()
    return f"{COMPILES_PREFIX}/{digest}.pdf"


def failure(error: SandboxError, request: CompileRequest) -> CompileFailed:
    errors = []
    if error.code == ErrorCode.compile_failed:
        errors = parse_errors(error.output, error.log, set(request.files))
    return CompileFailed(
        error=CompileError(
            code=error.code,
            message=MESSAGES[error.code],
            errors=errors,
            log=error.log,
            output=error.output,
        )
    )


async def reuse(storage: StorageProvider, key: str) -> bool:
    try:
        pdf = await storage.get(key)
    except KeyNotFoundError:
        return False
    # Written again so the cleanup counts its age from now.
    await storage.put(key, pdf)
    return True


async def run(deps: Deps, request: CompileRequest, job_try: int) -> CompileOutcome:
    try:
        version = await deps.sandbox.version()
        key = pdf_key(version, request)
        if await reuse(deps.storage, key):
            return CompileSucceeded(pdf_key=key, sandbox_version=version, cached=True)
        compiled = await deps.sandbox.compile(payload(request))
    except SandboxError as error:
        if error.retryable and job_try < deps.config.latex_max_tries:
            raise Retry(defer=deps.config.latex_retry_seconds * job_try) from error
        return failure(error, request)
    # Keyed by the version that built it, in case the sandbox changed since the health check.
    key = pdf_key(compiled.version, request)
    await deps.storage.put(key, compiled.pdf)
    return CompileSucceeded(pdf_key=key, sandbox_version=compiled.version)


async def compile_latex(ctx: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    """Returns a CompileOutcome as JSON. Errors are results, so readers always get one."""
    outcome: CompileOutcome
    try:
        request = CompileRequest.model_validate(body)
        outcome = await run(ctx["deps"], request, ctx["job_try"])
    except Retry:
        raise
    except ValidationError:
        log.exception("invalid compile job %s", ctx.get("job_id"))
        outcome = internal_failure()
    except Exception:
        log.exception("compile job %s crashed", ctx.get("job_id"))
        outcome = internal_failure()
    return outcome.model_dump(mode="json")


async def cleanup_compiles(ctx: dict[str, Any]) -> int:
    """Deletes compiled PDFs past their retention. Only ever touches the compiles folder."""
    deps: Deps = ctx["deps"]
    cutoff = datetime.now(UTC) - timedelta(hours=deps.config.compile_retention_hours)
    deleted = 0
    for item in await deps.storage.list_objects(COMPILES_PREFIX):
        if item.modified < cutoff:
            await deps.storage.delete(item.key)
            deleted += 1
    if deleted:
        log.info("deleted %d compiled PDFs older than %s", deleted, cutoff.isoformat())
    return deleted


def make_deps(config: WorkerConfig) -> Deps:
    return Deps(
        config=config,
        sandbox=SandboxClient.create(config.latex_sandbox_url, config.latex_http_timeout_seconds),
        storage=make_storage(config),
    )


class HideJobArguments(logging.Filter):
    """arq logs each job's arguments as it starts, and those are the user's sources."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 4 and "→" in str(record.msg):
            record.args = (*record.args[:2], "…", record.args[3])
        return True


def hide_job_arguments() -> None:
    arq_log = logging.getLogger("arq.worker")
    if not any(isinstance(f, HideJobArguments) for f in arq_log.filters):
        arq_log.addFilter(HideJobArguments())


def worker_settings(config: WorkerConfig) -> dict[str, Any]:
    """Keyword arguments for arq's Worker."""
    hide_job_arguments()

    async def startup(ctx: dict[str, Any]) -> None:
        ctx["deps"] = make_deps(config)

    async def shutdown(ctx: dict[str, Any]) -> None:
        if "deps" in ctx:
            await ctx["deps"].sandbox.close()

    return {
        "functions": [
            func(
                compile_latex,
                name=COMPILE_TASK,
                max_tries=config.latex_max_tries,
                # A health check and a compile, each bounded by the HTTP timeout.
                timeout=2 * config.latex_http_timeout_seconds + 30,
                keep_result=config.compile_result_ttl_seconds,
            )
        ],
        "cron_jobs": [cron(cleanup_compiles, minute=0, run_at_startup=True)],
        "queue_name": QUEUE_NAME,
        "redis_settings": redis_settings(config.redis_url),
        "job_serializer": serialize,
        "job_deserializer": deserialize,
        "max_jobs": config.latex_concurrency,
        "keep_result": config.compile_result_ttl_seconds,
        "health_check_interval": 30,
        # Results hold TeX logs, which quote the user's sources.
        "log_results": False,
        "on_startup": startup,
        "on_shutdown": shutdown,
    }
