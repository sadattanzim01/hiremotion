# LaTeX sandbox

Compiles untrusted LaTeX with [Tectonic](https://tectonic-typesetting.github.io/) 0.17.0. The LaTeX worker sends it source files over HTTP; nothing else in HireMotion runs TeX.

## Isolation

Each compile:

- runs Tectonic with `--untrusted` (no `\write18` or other insecure features) and `--only-cached` (no downloads);
- is chrooted into `/jail`, which holds only the static `tectonic` binary, a fontconfig stub, the read-only package cache and `/jail/work/<job>`. Files like `/etc/passwd` don't exist inside it;
- runs as its own uid per concurrency slot (`SANDBOX_UID_BASE + slot`), with no supplementary groups, no capabilities and `no_new_privs`. Its job directory is mode 0770 owned by that uid and group root, so other jobs can't read it, and every path outside it is unwritable;
- is limited by rlimits (CPU, memory, output file size, open files, processes) and a wall-clock timeout.

The container itself (see `docker/compose.yml`) is read-only, drops every capability except `CHOWN`, `SETUID`, `SETGID` and `SYS_CHROOT` (needed to jail each compile), and sits on an `internal` network with no route to the internet.

Tectonic's `--untrusted` alone is not enough: it still reads absolute paths like `/etc/passwd` and writes `\openout` files to absolute and `../` paths. The jail and permissions are what stop those.

## Packages

The image has no network at run time. TeX packages and fonts are cached at build time by compiling every file in `warmup/`; `warmup/templates.tex` covers the fonts and packages of the starter templates. The jail has no system fonts, so templates load fonts by file name through fontspec (e.g. `\setmainfont{texgyretermes}[Extension=.otf, UprightFont=*-regular, ...]`). If a template needs a package that fails with "not found", add a small document using it to `warmup/` and rebuild. The bundle URL and its content digest are pinned in the `Dockerfile`; the build fails if the digest changes.

Relative paths in `\input`, `\includegraphics` and similar resolve from the folder of the main file.

## API

`GET /health` returns `{"status": "ok", "version", "tectonic", "bundle_digest"}`. `version` is `<tectonic>+<bundle_digest>`: it changes whenever compile output can, so callers put it in cache keys. Both values come from the build args in the `Dockerfile`.

`POST /compile` with JSON:

```json
{
  "main": "main.tex",
  "files": {
    "main.tex": "\\documentclass{article}…",
    "photo.png": { "base64": "iVBORw0…" }
  }
}
```

Paths are relative, made of letters, digits, `.`, `-` and `_`, with no `.` or `..` segments.

| Status | Body |
| --- | --- |
| 200 | the PDF (`application/pdf`), with the sandbox version in `X-Sandbox-Version` |
| 400 | `{error: "bad_request", detail}` |
| 413 | `{error: "too_large", detail}`: request body or file count over the limit |
| 422 | `{error: "compile_failed" \| "output_too_large", log, output}`: TeX log tail and Tectonic's messages |
| 503 | `{error: "busy"}`: no compile slot came free in time |
| 504 | `{error: "timeout", log, output}` |

## Configuration

| Variable | Default | |
| --- | --- | --- |
| `SANDBOX_PORT` | 8080 | |
| `SANDBOX_TIMEOUT_SECONDS` | 30 | wall clock per compile |
| `SANDBOX_CPU_SECONDS` | 20 | CPU time per compile |
| `SANDBOX_MEMORY_MB` | 1024 | address space per compile |
| `SANDBOX_OUTPUT_MB` | 32 | largest file a compile may write |
| `SANDBOX_MAX_REQUEST_MB` | 16 | request body |
| `SANDBOX_MAX_FILES` | 100 | files per request |
| `SANDBOX_CONCURRENCY` | 2 | compiles at once |
| `SANDBOX_QUEUE_SECONDS` | 10 | wait for a free slot before 503 |
| `SANDBOX_UID_BASE` | 20000 | first per-slot uid |
| `SANDBOX_LOG_TAIL_CHARS` | 20000 | log returned on failure |
| `SANDBOX_KEEP_WORKDIRS` | unset | `1` keeps job directories (tests only) |

## Tests

```
docker/latex-sandbox/run-tests.sh
```

It builds the image, runs it hardened on an internal network, runs pytest from a second container on that network, then checks that the sandbox can't reach the internet and that no escape or `\write18` files exist anywhere in the container. Lint and types: `cd docker/latex-sandbox && uv run ruff check . && uv run mypy`.
