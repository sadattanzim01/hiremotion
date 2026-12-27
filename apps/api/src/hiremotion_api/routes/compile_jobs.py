import logging
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from hiremotion_api.config import Settings
from hiremotion_api.latex.models import (
    COMPILES_PREFIX,
    CompileJobRead,
    CompileRequest,
    CompileSucceeded,
)
from hiremotion_api.latex.queue import (
    CompileJob,
    CompileQueue,
    QueueFullError,
    QueueUnavailableError,
    payload_size,
)
from hiremotion_api.storage import InvalidKeyError, KeyNotFoundError, StorageProvider, check_key

log = logging.getLogger(__name__)

MIB = 1024 * 1024

router = APIRouter(prefix="/compile-jobs", tags=["compile"])


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_compile_queue(request: Request) -> CompileQueue:
    queue: CompileQueue = request.app.state.compile_queue
    return queue


def get_storage(request: Request) -> StorageProvider:
    storage: StorageProvider = request.app.state.storage
    return storage


SettingsDep = Annotated[Settings, Depends(get_settings)]
QueueDep = Annotated[CompileQueue, Depends(get_compile_queue)]
StorageDep = Annotated[StorageProvider, Depends(get_storage)]

Responses = dict[int | str, dict[str, Any]]
UNAVAILABLE: Responses = {503: {"description": "queue_full or queue_unavailable"}}
NOT_FOUND: Responses = {404: {"description": "Unknown or expired job"}}


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    responses={413: {"description": "Too many files or too large"}, **UNAVAILABLE},
)
async def create_compile_job(
    body: CompileRequest, queue: QueueDep, settings: SettingsDep, request: Request
) -> CompileJobRead:
    if len(body.files) > settings.compile_max_files:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"too many files: the limit is {settings.compile_max_files}",
        )
    if payload_size(body) > settings.compile_max_request_mb * MIB:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"files are over the {settings.compile_max_request_mb} MiB limit",
        )
    job_id = uuid.uuid4()
    try:
        await queue.enqueue(job_id, body)
    except QueueFullError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "queue_full") from None
    except QueueUnavailableError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "queue_unavailable") from None
    return CompileJobRead(id=job_id, status="queued")


async def get_job(queue: CompileQueue, job_id: uuid.UUID) -> CompileJob:
    try:
        job = await queue.get(job_id)
    except QueueUnavailableError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "queue_unavailable") from None
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "compile job not found")
    return job


@router.get("/{job_id}", responses={**NOT_FOUND, **UNAVAILABLE})
async def read_compile_job(job_id: uuid.UUID, queue: QueueDep, request: Request) -> CompileJobRead:
    job = await get_job(queue, job_id)
    read = CompileJobRead(id=job_id, status=job.status)
    if isinstance(job.outcome, CompileSucceeded):
        read.pdf_url = request.app.url_path_for("read_compile_job_pdf", job_id=str(job_id))
    elif job.outcome is not None:
        read.error = job.outcome.error
    return read


@router.get(
    "/{job_id}/pdf",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {}}, "description": "The PDF"},
        404: {"description": "Unknown or expired job, or the job has no PDF"},
        **UNAVAILABLE,
    },
)
async def read_compile_job_pdf(job_id: uuid.UUID, queue: QueueDep, storage: StorageDep) -> Response:
    job = await get_job(queue, job_id)
    if not isinstance(job.outcome, CompileSucceeded):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "compile job has no PDF")
    # The key comes from the worker's result, never from the request.
    key = job.outcome.pdf_key
    try:
        if not check_key(key).startswith(f"{COMPILES_PREFIX}/"):
            raise InvalidKeyError(key)
        pdf = await storage.get(key)
    except InvalidKeyError:
        log.error("compile job %s has an invalid PDF key: %r", job_id, key)
        raise HTTPException(status.HTTP_404_NOT_FOUND, "compile job has no PDF") from None
    except KeyNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PDF has expired") from None
    return Response(pdf, media_type="application/pdf")
