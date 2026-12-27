# HireMotion workers

ARQ workers on Redis. The package depends on `apps/api` for settings, storage and job models.

## LaTeX worker

The API queues a compile (`POST /compile-jobs`) and the worker runs it:

1. Asks the sandbox for its version (`GET /health`).
2. If `compiles/<sha256>.pdf` already exists, reuses it. The hash covers the sources and the sandbox version, so a new Tectonic or bundle compiles again.
3. Otherwise sends the sources to the sandbox and stores the PDF under that key with the `StorageProvider`.
4. Stores a result in Redis for `COMPILE_RESULT_TTL_SECONDS`: the PDF's storage key, or an error.

Errors are results, never exceptions, so `GET /compile-jobs/{id}` always gets an answer:

| Code | Cause |
| --- | --- |
| `compile_failed` | TeX error. `errors` lists file, line and message; `log` and `output` hold the tails. |
| `timeout` | The compile ran past the sandbox's limit. |
| `output_too_large` / `too_large` | Over the sandbox's output or request size limit. |
| `busy` | No sandbox slot came free, even after the retries. |
| `sandbox_unavailable` | The sandbox could not be reached, even after the retries. |
| `internal` | A bug on our side. Details are only in the worker log. |

Busy and unreachable sandboxes are retried up to `LATEX_MAX_TRIES` times, `LATEX_RETRY_SECONDS × try` apart. Every hour, a cron job deletes PDFs under `compiles/` older than `COMPILE_RETENTION_HOURS`. It never touches other folders.

Jobs travel as JSON, not ARQ's default pickle. The worker log never shows job arguments or results, because both hold the user's sources.

## Configuration

Every setting of the API (`REDIS_URL`, `STORAGE_BACKEND`, `FILES_DIR`, …) plus:

| Variable | Default | |
| --- | --- | --- |
| `LATEX_SANDBOX_URL` | `http://localhost:8080` | |
| `LATEX_HTTP_TIMEOUT_SECONDS` | 60 | above the sandbox's compile timeout plus its slot wait |
| `LATEX_CONCURRENCY` | 2 | compiles this worker runs at once |
| `LATEX_MAX_TRIES` | 5 | |
| `LATEX_RETRY_SECONDS` | 2 | |
| `COMPILE_RESULT_TTL_SECONDS` | 3600 | how long a job's status can be read |
| `COMPILE_RETENTION_HOURS` | 24 | |

The API's own limits are `COMPILE_QUEUE_MAX` (50), `COMPILE_MAX_FILES` (100) and `COMPILE_MAX_REQUEST_MB` (16).

## Tests

`uv run pytest` runs the unit tests. With `TEST_REDIS_URL` set, it also runs the worker against Redis. That Redis database is wiped. With `TEST_LATEX_SANDBOX_URL` also set, the pipeline tests compile through the real sandbox.

The log parser's fixtures in `tests/fixtures/sandbox` are real sandbox responses. After a Tectonic or bundle upgrade, recapture them with `uv run python tests/capture_fixtures.py <sandbox url>`.
