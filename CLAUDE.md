# HireMotion

Open-source, self-hosted job search platform: LaTeX resume and cover letter builder, job application tracker with analytics, and an AI mock interviewer (3D robot + webcam analysis).

Full design: `docs/SPEC.md`. Build order and tasks: `docs/ROADMAP.md`. Read both before starting work.

## Stack

- **Frontend:** Next.js (App Router) + React + TypeScript + Tailwind + shadcn/ui. dnd-kit (Kanban), Recharts (charts), Monaco (LaTeX editor), PDF.js (preview), React Three Fiber (3D robot), MediaPipe (webcam, in browser only).
- **Backend:** Python 3.12, FastAPI, Pydantic, SQLModel, Alembic.
- **Workers:** ARQ on Redis. Workers: latex, ai, speech, import, scheduler.
- **Storage:** PostgreSQL, Redis. Files on local disk (the `hiremotion-files` volume) by default; S3-compatible storage is an optional plugin. SQLite allowed for a lightweight local mode.
- **LaTeX:** Tectonic in a sandboxed container. Never enable shell-escape.
- **AI:** LiteLLM only. Never call a provider SDK directly. Providers: Claude, OpenAI, Ollama (local).
- **Speech:** faster-whisper (STT), Piper (TTS), Web Speech API as a browser fallback.
- **API types:** generate the TS client from FastAPI's OpenAPI schema with openapi-typescript. Never hand-write API types.
- **Run:** `docker compose up`.

## Repo layout

```
apps/web            Next.js frontend
apps/api            FastAPI app
apps/workers        ARQ workers (latex, ai, speech, import, scheduler)
packages/templates  LaTeX templates, one folder each: template.tex + manifest.json + preview.png
packages/prompts    AI prompts as .md files
packages/rubrics    interview grading rubrics (YAML)
packages/question-banks  interview question banks per industry (YAML)
assets/robots       .glb robot models
docker/             compose file + sandbox images
docs/               SPEC, ROADMAP, user and contributor docs
```

## Core principles

1. **Nothing hardcoded.** Statuses, job fields, templates, prompts, rubrics, question banks, the robot model, the voice and the timers are data, config or plugins. Users and contributors must be able to change them without touching core code.
2. **Master Profile is the single source of truth.** Resumes, cover letters and interview questions are generated from it.
3. **Auto by default, editable always.** Generated resume content can be customized. A bullet the user edits by hand is locked and never overwritten by regeneration.
4. **AI never invents experience.** Tailoring only rephrases or reorders what is in the profile. Show changes as a diff the user accepts or rejects.
5. **Privacy first.** All data stays local. Encrypt API keys at rest. Webcam video never leaves the browser.
6. **Providers are plugins.** LLM, STT, TTS and storage each go through an interface in the plugin registry.

## Coding rules

- Comments: simple and minimal. No filler, no banner comments, no restating the code.
- When changing a file, output the full file, not partial snippets.
- After every file change, `git add`, commit with a clear conventional message (`feat:`, `fix:`, `chore:`, `docs:`, `test:`), and push. End each reply with the commit command used.
- Python: Ruff + mypy clean, type hints everywhere, pytest for tests.
- TypeScript: strict mode, ESLint + Prettier clean, Vitest for unit tests, Playwright for end-to-end tests.
- Database changes only through Alembic migrations.
- Every new template must compile in CI.
- Keep changes small and focused on one roadmap task at a time.

## Commands

Fill these in as they are created.

```
docker compose up                                           # run everything
uv tool install pre-commit && pre-commit install            # git hooks, once per clone
pre-commit run --all-files                                  # run every hook on the whole repo
cd apps/api && uv sync                                      # install api deps
cd apps/api && uv run pytest                                # backend tests
cd apps/api && TEST_POSTGRES_URL=postgresql+psycopg://…/x_test uv run pytest  # db tests on Postgres too; wipes that db
cd apps/api && uv run ruff check . && uv run mypy           # lint + types
cd apps/api && uv run alembic upgrade head                  # apply migrations
cd apps/api && uv run alembic revision --autogenerate -m "…" # new migration
cd apps/api && uv run uvicorn hiremotion_api.main:app --reload  # dev server
cd apps/web && pnpm install                                 # install web deps
cd apps/web && pnpm dev                                     # web dev server (localhost:3000)
cd apps/web && pnpm test                                    # frontend tests
cd apps/web && pnpm exec playwright install chromium       # e2e browser, once per machine
cd apps/web && pnpm test:e2e                                # e2e tests (starts api + web on 8100/3100)
cd apps/web && pnpm lint && pnpm typecheck                  # lint + types
cd apps/web && pnpm format                                  # format with Prettier
cd apps/web && pnpm gen:api                                 # export OpenAPI schema + regenerate TS types
cd apps/web && pnpm gen:api:check                           # fail if generated TS types are stale
cd apps/api && uv run python -m hiremotion_api.openapi      # export apps/api/openapi.json only
cd apps/api && TEST_REDIS_URL=redis://localhost:6379/15 uv run pytest  # queue tests on Redis too; wipes that db
cd apps/api && uv run python scripts/template_previews.py --write-previews  # compile templates in the sandbox (localhost:8080), check pages + text layer, write preview.png
cd apps/workers && uv sync                                  # install worker deps
cd apps/workers && uv run pytest                            # worker tests
cd apps/workers && TEST_REDIS_URL=redis://localhost:6379/15 TEST_LATEX_SANDBOX_URL=http://localhost:8080 uv run pytest  # + Redis and real-sandbox pipeline tests; wipes that db
cd apps/workers && uv run ruff check . && uv run mypy       # worker lint + types
cd apps/workers && uv run python -m hiremotion_workers      # run the worker (needs Redis and the sandbox)
docker/latex-sandbox/run-tests.sh                           # build LaTeX sandbox + isolation tests (Docker)
cd docker/latex-sandbox && uv run ruff check . && uv run mypy  # sandbox lint + types
```

## License

AGPL-3.0. Contributors sign off commits (DCO): `git commit -s`.
