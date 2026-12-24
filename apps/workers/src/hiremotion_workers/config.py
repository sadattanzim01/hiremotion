from hiremotion_api.config import Settings
from pydantic import Field


class WorkerConfig(Settings):
    """The API's settings plus the workers' own, all from the environment."""

    latex_sandbox_url: str = "http://localhost:8080"
    # Above the sandbox's own compile timeout plus its wait for a free slot.
    latex_http_timeout_seconds: float = Field(60, gt=0)
    # Compiles run at once in this worker. More than the sandbox's slots only waits there.
    latex_concurrency: int = Field(2, ge=1)
    # Tries when the sandbox is busy or down, with a growing wait between them.
    latex_max_tries: int = Field(5, ge=1)
    latex_retry_seconds: float = Field(2, ge=0)
    # How long a finished job's status and result can be read.
    compile_result_ttl_seconds: int = Field(3600, ge=1)
    # Compiled PDFs are deleted this long after they were last written.
    compile_retention_hours: float = Field(24, gt=0)
