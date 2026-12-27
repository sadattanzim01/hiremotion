"""The ARQ queue that carries compile jobs from the API to the LaTeX worker."""

import asyncio
import dataclasses
import json
import logging
import uuid
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from arq import ArqRedis, create_pool
from arq.connections import RedisSettings
from arq.jobs import Job, JobStatus, SerializationError
from pydantic import ValidationError
from redis.exceptions import RedisError

from hiremotion_api.latex.models import (
    CompileError,
    CompileFailed,
    CompileOutcome,
    CompileRequest,
    ErrorCode,
    outcome_adapter,
)

log = logging.getLogger(__name__)

QUEUE_NAME = "hiremotion:latex"
COMPILE_TASK = "compile_latex"


# JSON both ways. ARQ's default is pickle, and loading a pickle can run code.
def serialize(data: Any) -> bytes:
    return json.dumps(data, separators=(",", ":")).encode()


def deserialize(raw: bytes) -> Any:
    return json.loads(raw)


def redis_settings(redis_url: str, **overrides: Any) -> RedisSettings:
    return dataclasses.replace(RedisSettings.from_dsn(redis_url), **overrides)


def payload(request: CompileRequest) -> dict[str, Any]:
    """The job argument, which is also the sandbox's request body."""
    return request.model_dump(mode="json")


def payload_size(request: CompileRequest) -> int:
    return len(serialize(payload(request)))


class QueueUnavailableError(Exception):
    pass


class QueueFullError(Exception):
    pass


@dataclass(frozen=True)
class CompileJob:
    status: Literal["queued", "running", "succeeded", "failed"]
    outcome: CompileOutcome | None = None


def internal_failure() -> CompileFailed:
    return CompileFailed(
        error=CompileError(code=ErrorCode.internal, message="The compile failed unexpectedly.")
    )


class CompileQueue(Protocol):
    async def enqueue(self, job_id: uuid.UUID, request: CompileRequest) -> None:
        """Raises QueueFullError or QueueUnavailableError."""
        ...

    async def get(self, job_id: uuid.UUID) -> CompileJob | None:
        """None once the job is unknown or its result has expired."""
        ...

    async def close(self) -> None: ...


class ArqCompileQueue:
    """Connects on first use, so the API runs without Redis until a compile is asked for."""

    def __init__(self, redis_url: str, max_jobs: int) -> None:
        # Fail fast instead of ARQ's default of retrying the connection for seconds.
        self.settings = redis_settings(redis_url, conn_retries=0, conn_timeout=2)
        self.max_jobs = max_jobs
        self._pool: ArqRedis | None = None
        self._lock = asyncio.Lock()

    async def pool(self) -> ArqRedis:
        async with self._lock:
            if self._pool is None:
                self._pool = await create_pool(
                    self.settings,
                    job_serializer=serialize,
                    job_deserializer=deserialize,
                    default_queue_name=QUEUE_NAME,
                )
            return self._pool

    async def enqueue(self, job_id: uuid.UUID, request: CompileRequest) -> None:
        try:
            pool = await self.pool()
            # The queue holds jobs that are waiting, running or waiting to retry.
            if await pool.zcard(QUEUE_NAME) >= self.max_jobs:
                raise QueueFullError
            job = await pool.enqueue_job(COMPILE_TASK, payload(request), _job_id=str(job_id))
        except (RedisError, OSError) as exc:
            log.warning("compile queue unavailable: %s", exc)
            raise QueueUnavailableError from exc
        if job is None:
            raise RuntimeError(f"compile job {job_id} already exists")

    async def get(self, job_id: uuid.UUID) -> CompileJob | None:
        try:
            pool = await self.pool()
            job = Job(str(job_id), pool, _queue_name=QUEUE_NAME, _deserializer=deserialize)
            status = await job.status()
            if status == JobStatus.complete:
                return await self.finished(job)
        except (RedisError, OSError) as exc:
            log.warning("compile queue unavailable: %s", exc)
            raise QueueUnavailableError from exc
        if status == JobStatus.in_progress:
            return CompileJob("running")
        if status in (JobStatus.queued, JobStatus.deferred):
            return CompileJob("queued")
        return None

    async def finished(self, job: Job) -> CompileJob | None:
        try:
            info = await job.result_info()
        except SerializationError:
            log.exception("unreadable result for compile job %s", job.job_id)
            return CompileJob("failed", internal_failure())
        if info is None:
            return None
        if not info.success:
            log.error("compile job %s raised: %s", job.job_id, info.result)
            return CompileJob("failed", internal_failure())
        try:
            outcome = outcome_adapter.validate_python(info.result)
        except ValidationError:
            log.exception("invalid result for compile job %s", job.job_id)
            return CompileJob("failed", internal_failure())
        return CompileJob(outcome.status, outcome)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.aclose()
            self._pool = None
