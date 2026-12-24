from typing import Any

from arq.worker import Worker

from hiremotion_workers.config import WorkerConfig
from hiremotion_workers.latex import Deps, worker_settings


async def run_burst(config: WorkerConfig, deps: Deps) -> None:
    """Runs the worker until the queue is empty, with the given dependencies."""

    async def startup(ctx: dict[str, Any]) -> None:
        ctx["deps"] = deps

    settings = worker_settings(config)
    settings.update(
        on_startup=startup,
        on_shutdown=None,
        cron_jobs=[],
        burst=True,
        handle_signals=False,
        poll_delay=0.05,
    )
    worker = Worker(**settings)
    try:
        await worker.main()
    finally:
        await worker.close()
