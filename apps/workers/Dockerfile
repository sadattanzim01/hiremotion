# Build from apps/: the workers install the api package from ../api.
#   docker build -f workers/Dockerfile apps
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app/workers
COPY api/pyproject.toml /app/api/
COPY api/src /app/api/src
COPY workers/pyproject.toml workers/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-editable
COPY workers/src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim
# Same uid as the api image, so both can read and write the shared files volume.
RUN useradd --create-home --uid 1000 hiremotion \
    && mkdir -p /data/files && chown hiremotion /data/files
WORKDIR /app/workers
COPY --from=build /app/workers/.venv /app/workers/.venv
ENV PATH="/app/workers/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER hiremotion
# The worker refreshes its health record in Redis every 30 seconds.
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD ["python", "-m", "hiremotion_workers", "--check"]
CMD ["python", "-m", "hiremotion_workers"]
