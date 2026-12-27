# syntax=docker/dockerfile:1
# LaTeX sandbox: Tectonic behind a small compile server. See README.md.

ARG TECTONIC_VERSION=0.17.0
ARG TECTONIC_BUNDLE_URL=https://relay.fullyjustified.net/default_bundle_v33.tar
# Content digest of that bundle; the build fails if the cached bundle differs.
ARG TECTONIC_BUNDLE_DIGEST=6ffe055852f8faf66c0acbe1a7fb27f87b869a90bad1204f3bf4d9683f597c7c

# Release tarballs, checked against the sha256 GitHub publishes for each asset.
FROM python:3.12-slim AS tectonic-amd64
ARG TECTONIC_VERSION
ADD --checksum=sha256:8533d07f9ccbd7a65824b9e0459041bca34af1eb33daba48f59215593753a3b7 \
    https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40${TECTONIC_VERSION}/tectonic-${TECTONIC_VERSION}-x86_64-unknown-linux-musl.tar.gz \
    /tmp/tectonic.tar.gz

FROM python:3.12-slim AS tectonic-arm64
ARG TECTONIC_VERSION
ADD --checksum=sha256:b10954a95404f3ab2328d2fa59a5ebab8e657f893fab096f98be8db7c0c979b8 \
    https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40${TECTONIC_VERSION}/tectonic-${TECTONIC_VERSION}-aarch64-unknown-linux-musl.tar.gz \
    /tmp/tectonic.tar.gz

# The jail: static binary, fontconfig stub and the package cache, warmed with network access
# here so compiles never need it.
FROM tectonic-${TARGETARCH} AS jail
ARG TECTONIC_BUNDLE_URL
ARG TECTONIC_BUNDLE_DIGEST
RUN mkdir -p /jail/bin /jail/work \
    && tar -xzf /tmp/tectonic.tar.gz -C /jail/bin tectonic \
    && chmod 0755 /jail/bin/tectonic
COPY jail/ /jail/
COPY warmup/ /tmp/warmup/
RUN cd /tmp/warmup \
    && for doc in *.tex; do \
         TECTONIC_CACHE_DIR=/jail/cache /jail/bin/tectonic --untrusted \
           --bundle "$TECTONIC_BUNDLE_URL" --outdir /tmp "$doc" || exit 1; \
       done \
    && test -d "/jail/cache/bundles/data/$TECTONIC_BUNDLE_DIGEST" \
    && chmod -R a+rX,go-w /jail

# Runs the integration tests from a second container on the sandbox's network.
FROM python:3.12-slim AS test
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen
COPY server.py ./
COPY tests ./tests
ENV PATH="/app/.venv/bin:$PATH"
CMD ["pytest"]

FROM python:3.12-slim
ARG TECTONIC_VERSION
ARG TECTONIC_BUNDLE_URL
ARG TECTONIC_BUNDLE_DIGEST
# The version and digest are reported by /health and on each PDF, for cache keys.
ENV TECTONIC_VERSION=$TECTONIC_VERSION \
    TECTONIC_BUNDLE_URL=$TECTONIC_BUNDLE_URL \
    TECTONIC_BUNDLE_DIGEST=$TECTONIC_BUNDLE_DIGEST \
    PYTHONUNBUFFERED=1
COPY --from=jail /jail /jail
COPY server.py /app/server.py
# Runs as root to chroot and switch each compile to an unprivileged per-slot uid.
# Compose drops every capability except CHOWN, SETUID, SETGID and SYS_CHROOT.
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"]
CMD ["python", "/app/server.py"]
