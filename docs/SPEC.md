# HireMotion — Design Specification

## 1. Overview

HireMotion is a self-hosted, open-source job search platform. It is single-user for v1 and runs locally with `docker compose up`. It has four modules that share one Master Profile:

1. **Master Profile:** structured data about the user, entered once.
2. **Resume & Cover Letter Studio:** LaTeX documents generated from the profile, tailored per job.
3. **Job Tracker & Dashboard:** Kanban board of applications, with analytics.
4. **Interview Room:** AI mock interview with a 3D suited robot, voice, webcam analysis and a review report.

**Goals:** genuinely useful and free, easy to self-host, easy to contribute to, and every option editable.

**Non-goals for v1:** a public hosted service, multi-user accounts, a mobile app.

## 2. Architecture

```
Browser (Next.js + TypeScript)
  Profile & Settings | Resume Studio | Tracker & Dashboard | Interview Room | Webcam + Voice
        |  REST + WebSocket (typed TS client generated from OpenAPI)
API server (Python FastAPI)
  Auth & Settings | Profile & Documents API | Jobs & Analytics API | Interview API | Plugin registry
        |  queue heavy jobs (ARQ on Redis)
Background workers
  LaTeX worker | Speech worker | Job import worker | Scheduler | AI worker
        |                                                    |
Storage                                              AI providers
  PostgreSQL | Redis | Local files | Editable files on disk    Cloud LLMs via user's API key, or Ollama locally
```

- **Browser:** all UI. Webcam analysis (MediaPipe) runs here only.
- **API:** CRUD, settings, analytics, interview session control over WebSocket.
- **Workers:**
  - LaTeX: compiles with Tectonic in a sandboxed container (no shell-escape, CPU/time/memory caps, no network).
  - AI: every LLM call goes through LiteLLM.
  - Speech: faster-whisper for STT, Piper for TTS with viseme data for lip-sync.
  - Import: scrapes a job posting from a pasted URL and sanitizes it.
  - Scheduler: marks jobs Ghosted after N days without updates.
- **File storage:** generated PDFs and uploads go through `StorageProvider`. The default is local files in the `hiremotion-files` Docker volume; S3-compatible storage is an optional plugin.
- **Editable files on disk:** `templates/`, `prompts/`, `rubrics/`, `question-banks/`, `robots/`.

## 3. Modules

### 3.1 Master Profile

- Sections: contact, summary, links, experience, projects, education, skills, certifications, awards, volunteering, custom sections.
- Each item has ordered bullets and tags (for filtering by role/industry).
- Import from a PDF resume or LinkedIn export using AI parsing. The user reviews the result before saving.

### 3.2 Resume & Cover Letter Studio

- **Template library** across 8+ industries: tech, finance, healthcare, law, academia (long CV), education, creative, trades, new grad.
- **Template format:** a folder with:
  - `template.tex` using custom delimiters (`<< field >>`, `<% for %>`), so they don't clash with LaTeX braces
  - `manifest.json` (id, name, industry, page limit, supported sections, fonts, author, version)
  - `preview.png`
- **Auto mode:** the document is generated from the profile, using the template plus section and bullet selection.
- **Customize mode:**
  - edit any bullet or section text, and an edited bullet is locked
  - reorder or hide sections
  - edit raw LaTeX in Monaco
- **Live preview:** debounced compile, PDF.js render, target under 3 s.
- **Tailor to a job:**
  1. pick a job from the tracker
  2. extract keywords and requirements from the JD
  3. the AI selects and rephrases bullets, inventing nothing
  4. show a diff, and the user accepts or rejects each change
- **ATS score:** keyword match %, missing keywords, formatting checks.
- **Cover letters:** generated from the profile, the JD and a tone preset, using LaTeX cover letter templates.
- **Versions:** every saved document is versioned and linked to the job it was sent to.
- **Export:** PDF and `.tex` source.

### 3.3 Job Tracker & Dashboard

- **Kanban** columns: Wishlist, Applied, Interviewing, Offer, Rejected, Ghosted. Columns live in a `statuses` table, so they can be added, renamed and reordered.
- **Job card fields:** company, role, JD text, URL, salary, location, remote/hybrid, source, date applied, deadline, contacts, notes, resume version, cover letter, plus custom fields.
- **Auto-Ghosted:** the scheduler moves a job to Ghosted after N days without a status change (N is configurable, and the rule can be turned off).
- **Add a job:** manually, by pasting a URL (scraped), or by CSV import. CSV export is available too.
- **Status history:** every change is logged in `job_events`.
- **Dashboard:**
  - funnel and conversion between stages
  - response rate and average time to first response
  - applications per week
  - outcomes by source and by resume version
  - Ghosted rate

### 3.4 Interview Room

1. **Pick a job** from Applied or Interviewing.
2. **Generate questions** from the JD, the resume version sent, the company name, the question bank for the industry and a difficulty setting. The mix covers behavioral, technical, role-specific and situational questions. The user can edit, remove or add questions before starting.
3. **Session:**
   - The 3D robot in a suit (React Three Fiber, `.glb` model with idle, talking and listening animations) asks each question.
   - Its voice comes from Piper TTS, with lip-sync from visemes.
   - The user answers by voice (faster-whisper transcript) or text.
   - Optional AI follow-up questions, and an optional timer per answer.
4. **Webcam (optional, browser only):** MediaPipe tracks eye contact (gaze toward the camera), head movement, posture, smiling and expression, and fidgeting, sampled into a per-answer timeline.
5. **Review report:**
   - per-question scores on the rubric (STAR structure, relevance, specificity, clarity, confidence)
   - filler-word count and pace (WPM)
   - webcam metrics and timeline
   - a stronger example answer
   - an overall readiness score and the top 3 things to improve
6. **History:** sessions are saved per job, with progress tracked over time.

Rubrics and question banks are YAML files and can be edited.

### 3.5 Settings

- AI provider and model for each feature (tailoring, cover letters, questions, grading), with API keys encrypted at rest.
- Speech providers, voice and robot model.
- Ghosted timer, theme and feature flags.
- Prompt editor for `packages/prompts/*.md`.
- Export or delete all data.

## 4. Data model (PostgreSQL)

| Table | Key fields |
|---|---|
| profiles | full name, headline, email, phone, location, summary, links (JSON) |
| experiences | profile, company, title, location, start/end date, is current, position, tags |
| projects | profile, name, role, URL, start/end date, is current, position, tags |
| education | profile, institution, degree, field of study, location, grade, start/end date, is current, position, tags |
| skills | profile, name, category, position, tags |
| bullets | one parent (experience, project or education), text, position, tags |
| certifications, awards, volunteering, custom sections | later; same shape as the item tables |
| bullet_locks | bullet, locked text |
| templates | id, industry, manifest, version |
| documents | type (resume/cover_letter), template, job, LaTeX source, PDF path, version, parent version |
| jobs | company, role, JD, URL, salary, location, source, status, dates |
| statuses | name, order, colour, is_default |
| custom_fields | name, type (text/date/number/select), options |
| job_custom_values | job, field, value |
| job_events | job, from status, to status, timestamp |
| contacts | name, role, email, LinkedIn, job |
| interview_sessions | job, document, mode, difficulty, started, ended, overall score |
| questions | session, text, category, order |
| answers | question, transcript, audio path, scores (JSON), feedback, better answer, webcam metrics (JSON) |
| settings | key, value (JSON) |
| providers | kind (llm/stt/tts/storage), name, config (JSON), encrypted key |

Conventions:

- Primary keys are UUIDs. Every table has `created_at` and `updated_at` (UTC).
- Dates on profile items are `YYYY` or `YYYY-MM` text; an item with `is_current` has no end date.
- `position` orders items and bullets. It is not unique, so reordering never conflicts.
- Tags are a JSON list of strings (JSONB on Postgres).
- Children are deleted with their parent (`ON DELETE CASCADE`).
- Single-user v1: the schema allows several profiles, the API exposes one.

## 5. Plugin interfaces

```python
class LLMProvider(Protocol):
    async def complete(self, messages: list[Message], **opts) -> str: ...
    async def stream(self, messages: list[Message], **opts) -> AsyncIterator[str]: ...

class STTProvider(Protocol):
    async def transcribe(self, audio: bytes) -> Transcript: ...

class TTSProvider(Protocol):
    async def speak(self, text: str, voice: str) -> SpeechResult: ...  # audio + visemes

class StorageProvider(Protocol):
    async def put(self, key: str, data: bytes) -> str: ...
    async def get(self, key: str) -> bytes: ...
```

Providers register with the plugin registry, and the active one per feature is chosen in Settings. Storage ships with `LocalStorageProvider`; an `S3StorageProvider` can be added as an optional plugin.

## 6. Functional requirements

| Module | Must do | Phase |
|---|---|---|
| Profile | Enter experience, projects, skills, education once | v0.1 |
| Profile | Import from a PDF resume or LinkedIn export | v0.2 |
| Studio | Template library across 8+ industries | v0.1 (5 templates), grows after |
| Studio | Auto-fill LaTeX from profile, live PDF preview | v0.1 |
| Studio | Customize: edit and lock bullets, raw LaTeX mode | v0.1 |
| Studio | Tailor to a job: diff, accept/reject, nothing invented | v0.2 |
| Studio | ATS keyword match score + missing keywords | v0.2 |
| Studio | Cover letters from profile + JD + tone | v0.2 |
| Studio | Version history linked to each job | v0.2 |
| Tracker | Kanban: Wishlist, Applied, Interviewing, Offer, Rejected, Ghosted | v0.1 |
| Tracker | Custom columns + fields; auto-Ghosted after N days | v0.1 |
| Tracker | Add a job by pasting its URL; CSV import/export | v0.2 |
| Dashboard | Funnel, response rate, time to reply, weekly volume | v0.2 |
| Dashboard | Outcomes by resume version and source | v0.2 |
| Interview | Pick a job from Applied/Interviewing, generate questions | v0.3 |
| Interview | Text mock interview with follow-up questions | v0.3 |
| Interview | Review report: per-question score + better answer | v0.3 |
| Interview | Voice in/out, 3D suited robot with lip-sync | v0.4 |
| Interview | Webcam: eye contact, posture, expression timeline | v0.4 |
| Interview | Session history and progress over time | v0.4 |
| Settings | AI provider per feature; edit prompts and rubrics | v0.2 |
| Extension | Browser extension to clip job posts | v1.0 |

## 7. Non-functional requirements

| Area | Requirement |
|---|---|
| Privacy | All data stays local; API keys encrypted; export or delete everything |
| Security | LaTeX sandboxed: no shell-escape, no network, CPU/time/memory caps |
| Security | Uploads type-checked and size-limited; scraped pages sanitized |
| Performance | PDF preview under 3 s; AI output streamed |
| Portability | macOS, Windows, Linux via Docker; SQLite lite mode |
| Offline | Works fully with Ollama + local speech, no internet |
| Accessibility | Keyboard navigation, screen-reader labels, WCAG AA contrast |
| Extensibility | Templates, prompts, rubrics, statuses, robot are data or plugins |
| Quality | Tests in CI; every template compiled on every PR |
| Licensing | AGPL-3.0 + DCO sign-off on commits |

## 8. Tech stack

| Layer | Tech |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind, shadcn/ui |
| UI | dnd-kit, Recharts, Monaco, PDF.js |
| 3D robot | Three.js, React Three Fiber, Blender (.glb) |
| Webcam | MediaPipe (browser) |
| Backend | Python 3.12, FastAPI, Pydantic |
| Database | PostgreSQL, SQLModel, Alembic |
| Queue | Redis, ARQ |
| LaTeX | Tectonic in a locked-down container |
| AI | LiteLLM → Claude / OpenAI / Ollama |
| Speech | faster-whisper, Piper TTS, Web Speech fallback |
| Files | Local volume by default, S3-compatible optional |
| API client | openapi-typescript |
| Testing | pytest, Vitest, Playwright |
| Code quality | Ruff, mypy, ESLint, Prettier, pre-commit |
| CI/CD | GitHub Actions |
| Run | Docker Compose |
| Docs | MkDocs Material |

## 9. Requirements to build it

- Python 3.12+, Node.js 22.22+ or 24.15+ with pnpm, Docker + Docker Compose, Git, VS Code.
- Blender (free) or a ready-made `.glb` robot model.
- An AI API key, or Ollama with an ~8B model.
- A public GitHub repo with Actions, Issues, Projects and Discussions enabled.
- Repo files: LICENSE, README, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, plus a template contribution guide.

## 10. Open questions

- Accounts: single-user, no login, for v1 (assumed).
- Desktop app (Tauri) after v1.0 (assumed).
- Job entry in v1: manual + paste URL, browser extension later (assumed).
- Project name: HireMotion (decided).
