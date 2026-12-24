# HireMotion — Roadmap

Work one task at a time, in order. Mark a task `[x]` when it is merged.

## v0.1 Foundation

### Setup
- [x] Monorepo layout from `CLAUDE.md`, AGPL-3.0 LICENSE, README stub, .gitignore, .editorconfig
- [x] `docker/compose.yml` with postgres, redis, api, web, workers (local file volume)
- [x] FastAPI skeleton: health route, settings via pydantic-settings, SQLModel + Alembic set up
- [x] Next.js skeleton: Tailwind, shadcn/ui, app shell with sidebar (Profile, Studio, Tracker, Interview, Settings)
- [x] OpenAPI → TS client generation script (`pnpm gen:api`)
- [x] pre-commit with Ruff, mypy, ESLint, Prettier
- [x] GitHub Actions: lint + tests for api and web
- [x] Playwright end-to-end setup in CI, starting with a Master Profile test

### Master Profile
- [x] Models + migrations: profiles, experiences, projects, education, skills, bullets
- [x] CRUD API with tests
- [x] Profile editor UI: sections, add/edit/reorder items and bullets, tags
- [x] More profile sections: certifications, awards, volunteering, custom sections (models, API, UI)

### LaTeX pipeline
- [x] Sandboxed Tectonic image (no shell-escape, no network, limits)
- [ ] LaTeX worker: compile job via ARQ, store PDF via StorageProvider, return errors cleanly
- [ ] Template loader: read `packages/templates/*/manifest.json`, render with custom delimiters
  - Templates must render custom sections generically (any title, any number of items), not per section name
- [ ] 5 starter templates: tech, finance, healthcare, academia CV, general/new grad
- [ ] CI job that compiles every template with sample data

### Resume Studio
- [ ] Documents model + migration with versions
- [ ] Generate a resume from profile + chosen template
- [ ] Live PDF preview (debounced compile, PDF.js)
- [ ] Customize mode: edit a bullet → lock it; hide/reorder sections
- [ ] Raw LaTeX mode in Monaco
- [ ] Export PDF and .tex

### Tracker
- [ ] Models + migrations: jobs, statuses (seed 6 defaults), custom_fields, job_events, contacts
- [ ] Jobs API with status change → job_events
- [ ] Kanban UI with dnd-kit, job detail drawer
- [ ] Settings: add/rename/reorder statuses, custom fields
- [ ] Scheduler: auto-Ghosted after N days (configurable)

### Release
- [ ] README with screenshots, one-command setup, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY
- [ ] Tag v0.1.0

## v0.2 Smart documents
- [ ] Plugin registry + LLMProvider via LiteLLM; Settings page for provider/model per feature, encrypted keys
- [ ] Prompts loaded from `packages/prompts/*.md`, editable in Settings
- [ ] JD keyword extraction
- [ ] Tailor to job: AI bullet selection/rephrasing, diff view, accept/reject, no-invention guard
- [ ] ATS score + missing keywords panel
- [ ] Cover letter templates + generation with tone presets
- [ ] Link document versions to jobs
- [ ] Paste-URL job import worker (scrape + sanitize)
- [ ] CSV import/export
- [ ] Dashboard: funnel, response rate, time to reply, weekly volume, outcomes by resume version and source
- [ ] Profile import from PDF / LinkedIn export
- [ ] Custom sections: per-section field schema
- [ ] Tag v0.2.0

## v0.3 Interview (text)
- [ ] Question banks + rubrics as YAML
- [ ] Interview models + migrations
- [ ] Pick job → generate questions → edit list
- [ ] Text session over WebSocket with AI follow-ups
- [ ] Grading worker: rubric scores, better answer, filler words
- [ ] Review report page
- [ ] Tag v0.3.0

## v0.4 Interview (full)
- [ ] STT/TTS provider interfaces; faster-whisper + Piper speech worker; Web Speech fallback
- [ ] Voice answers with pace (WPM) and filler-word stats
- [ ] 3D suited robot (.glb) with idle/talk/listen animations in React Three Fiber
- [ ] Lip-sync from TTS visemes
- [ ] MediaPipe webcam metrics + timeline in report
- [ ] Session history and progress charts
- [ ] Tag v0.4.0

## v1.0 Launch
- [ ] More templates (law, education, creative, trades)
- [ ] Browser extension to clip job posts
- [ ] Docs site (MkDocs Material), demo GIFs, good-first-issue labels
- [ ] Tag v1.0.0

## Later
- [ ] Desktop app (Tauri)
- [ ] Optional multi-user mode
- [ ] Hosted version
