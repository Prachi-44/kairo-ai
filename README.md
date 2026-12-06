# KAIRO

Repository-aware AI task engineering and validation platform, built for the Innodata
Frontier AI Hackathon, Track 1: Coding Task Factory.

KAIRO studies real open-source repositories, finds feature-development opportunities,
generates coding tasks with reference solutions and tests, packages them for Harbor v0.25.x,
and validates the result independently, keeping evidence for every claim.

Approved repositories: `pallets/click` (initial target), `colinhacks/zod`,
`open-source-parsers/jsoncpp`. Nothing else can be cloned.

> **This is a starter, not a working product.** Read `docs/IMPLEMENTATION_STATUS.md` for
> exactly what exists. The test suite was written but **has not been executed**, because the
> authoring environment had no network access to install dependencies.

## Repository layout

```
backend/                Python package `kairo` (FastAPI + Pydantic v2)
  src/kairo/
    models/             typed data contracts shared by every module
    interfaces.py       Protocols that modules implement
    repositories/       approved-repo allowlist, git clone / commit pinning
    analyzer/           language inventory, Python symbol index (stdlib ast)
    llm/                LLM client seam, prompts, response parsing
    tasks/              opportunity discovery and task generation
    quality/            static task checks, validation report assembly
    solutions/          reference solution generation
    testgen/            test generation
    execution/          subprocess runner, git worktrees, fail-to-pass validator
    evidence/           hashed, file-backed evidence store
    harbor/             Harbor spec notes, task-folder writer, CLI wrapper
    pipeline/           stage registry and orchestrator
    api/                FastAPI app and routes
  tests/                pytest unit tests
  scripts/              schema export
frontend/               React + Vite + TypeScript dashboard (white / light blue)
docs/                   architecture, status, Harbor notes, roadmap
```

## Setup

Requirements: Python 3.11+, git, Node 18+ for the frontend. Docker and Harbor 0.25.x are
needed later for validation.

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest                      # run this first; see NEXT_STEPS_FOR_ANTIGRAVITY.md
python scripts/export_schemas.py ../schemas
python -m kairo                       # API on http://127.0.0.1:8000

# frontend (second terminal)
cd frontend
npm install
npm run typecheck
npm run dev                           # http://localhost:5173, proxies /api to the backend
```

`make` targets wrap the same commands (`make test`, `make api`, `make frontend`).

## Configuration

Environment variables only; see `.env.example`. The app reads the process environment and
does not load `.env` files itself.

| Variable | Purpose | Default |
| --- | --- | --- |
| `KAIRO_ENV` | environment label | `development` |
| `KAIRO_LOG_LEVEL` | logging level | `INFO` |
| `KAIRO_DATA_DIR` | clones, workspaces, evidence, stored records | `./var` |
| `KAIRO_COMMAND_TIMEOUT_SEC` | per-command timeout | `600` |
| `KAIRO_MAX_COMMAND_OUTPUT_CHARS` | captured output cap per stream | `200000` |
| `KAIRO_CORS_ORIGINS` | comma-separated allowed origins | `http://localhost:5173` |
| `KAIRO_HARBOR_EXECUTABLE` | Harbor CLI name or path | `harbor` |
| `KAIRO_LLM_PROVIDER`, `KAIRO_LLM_MODEL`, `KAIRO_LLM_API_KEY` | LLM adapter settings (no adapter ships) | unset |

## API

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | liveness and version |
| `GET /api/repositories/approved` | the three allowlisted repositories |
| `POST /api/repositories/{id}/clone` | clone or fetch, optional `commit` |
| `GET /api/repositories/{id}` | checkout record |
| `POST /api/repositories/{id}/analyze` | analyze the checkout |
| `GET /api/repositories/{id}/profile` | last stored analysis |
| `GET /api/pipeline/stages` | stage registry with honest implementation status |
| `POST /api/pipeline/runs`, `GET /api/pipeline/runs` | run the pipeline, list runs |
| `GET /api/tasks`, `GET /api/tasks/{id}` | generated tasks and quality reports |
| `GET /api/harbor/status` | Harbor CLI detection and spec status |

Errors return `{"error": "<code>", "message": "..."}`.

## Documentation

- `NEXT_STEPS_FOR_ANTIGRAVITY.md` start here when continuing development
- `docs/ARCHITECTURE.md` design and data flow
- `docs/IMPLEMENTATION_STATUS.md` what is built, scaffolded and missing
- `docs/HARBOR_INTEGRATION.md` what is and is not known about Harbor 0.25.x
- `docs/ROADMAP.md` phased plan
- `AGENTS.md` rules for AI coding agents
