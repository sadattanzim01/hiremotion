# HireMotion

[![CI](https://github.com/sadattanzim01/hiremotion/actions/workflows/ci.yml/badge.svg)](https://github.com/sadattanzim01/hiremotion/actions/workflows/ci.yml)

Open-source, self-hosted job search platform. Build LaTeX resumes, track applications and practise interviews, all on your own machine.

> **Status:** early development, not usable yet. See the [roadmap](docs/ROADMAP.md).

## Modules

- **Master Profile:** enter your experience, projects, education and skills once.
- **Resume & Cover Letter Studio:** LaTeX documents generated from your profile and tailored to each job.
- **Job Tracker & Dashboard:** a Kanban board of applications, with analytics.
- **Interview Room:** an AI mock interviewer with a 3D robot, voice and webcam feedback.

## Quick start

Not usable yet: only the database and queue start for now.

```sh
cp .env.example .env    # optional, every setting has a default
docker compose up
```

Files are stored locally in the `hiremotion-files` Docker volume. S3-compatible storage will be an optional plugin.

## Docs

- [Design specification](docs/SPEC.md)
- [Roadmap](docs/ROADMAP.md)

## License

© 2026 Sadat Tanzim and HireMotion contributors.

Licensed under [AGPL-3.0](LICENSE). Contributions must be signed off under the [DCO](https://developercertificate.org/): `git commit -s`. Install the git hooks once per clone: `uv tool install pre-commit && pre-commit install`.
