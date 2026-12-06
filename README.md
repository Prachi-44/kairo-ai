# KAIRO — Repository-Aware AI Task Engineering & Validation Platform

Built for the Innodata Frontier AI Hackathon (Track 1: Coding Task Factory).

KAIRO analyzes real open-source repositories, discovers repository-grounded feature-development
opportunities, generates structured coding tasks with reference implementations and independent
tests, runs fail-to-pass + regression + negative fault-detection validation in isolated
containers, packages tasks for Harbor v0.25.x, and preserves SHA-256-verified evidence.

Approved repositories: `pallets/click` (initial target), `colinhacks/zod`,
`open-source-parsers/jsoncpp`. Nothing else can be cloned.

> Read `docs/IMPLEMENTATION_STATUS.md` and `docs/HARBOR_INTEGRATION.md` for exact
> verification status and current host environment blockers (Docker Desktop daemon & LLM API key).

## Repository layout

```text
backend/                Python package `kairo` (FastAPI + Pydantic v2)
  src/kairo/
    models/             typed Pydantic data contracts
    interfaces.py       Protocols separating pipeline modules
    repositories/       approved-repo allowlist, git clone / commit pinning
    analyzer/           file inventory, dependencies, test discovery, Python AST symbols
    llm/                provider-independent HTTP LLM client, grounded prompts, parsers
    tasks/              repository-grounded opportunity discovery and task generation
    quality/            11-check quality & duplicate engine, report assembly & Markdown export
    solutions/          reference solution generation and diff file tracking
    testgen/            independent test generation with requirement traceability
    environment/        per-task pinned non-root Dockerfile generation
    execution/          CommandRunner, git worktrees, JUnit XML parser, DockerTaskExecutor
    evidence/           SHA-256 file-backed evidence store
    harbor/             Harbor 0.25.0 spec, TaskConfig-validated writer, CLI + JobResult parser
    pipeline/           stage registry and orchestrator
    api/                FastAPI app and routes
  scripts/              schema export (`export_schemas.py`) and Click demo seed (`seed_click_demo.py`)
  tests/                pytest unit & integration tests
frontend/               React + Vite + TypeScript dashboard (6 screens, white / light blue)
docs/                   architecture, status, Harbor notes, roadmap, technical decisions, demo script
schemas/                generated JSON Schemas exported from Pydantic models
```

## Setup (Windows PowerShell)

Requirements: Python 3.11+, Git, Node.js 18+, Docker Desktop (required for container execution and Harbor `oracle`/`nop` trials).

```powershell
# 1. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,harbor]"
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe scripts/export_schemas.py ../schemas
.\.venv\Scripts\python.exe -m kairo          # API on http://127.0.0.1:8000

# 2. Frontend (second PowerShell terminal)
cd frontend
npm install
npm run typecheck
npm run build
npm run dev                                  # UI on http://localhost:5173 (proxies /api)
```

## Configuration

KAIRO reads configuration from process environment variables only (see `.env.example`):

| Variable | Purpose | Default |
| --- | --- | --- |
| `KAIRO_ENV` | environment label | `development` |
| `KAIRO_LOG_LEVEL` | logging level | `INFO` |
| `KAIRO_DATA_DIR` | clones, workspaces, evidence, stored records | `./var` |
| `KAIRO_COMMAND_TIMEOUT_SEC` | per-command timeout | `600` |
| `KAIRO_MAX_COMMAND_OUTPUT_CHARS` | captured output cap per stream | `200000` |
| `KAIRO_CORS_ORIGINS` | comma-separated allowed origins | `http://localhost:5173` |
| `KAIRO_HARBOR_EXECUTABLE` | Harbor CLI name or path | `harbor` (auto-resolves `.venv` sibling) |
| `KAIRO_LLM_PROVIDER` | `gemini`, `openai`, `openai_compatible`, `anthropic` | unset |
| `KAIRO_LLM_MODEL` | provider model identifier | unset |
| `KAIRO_LLM_API_KEY` | provider API key (`repr=False`, stripped from child tasks) | unset |
| `KAIRO_LLM_BASE_URL` | optional custom base URL (`openai_compatible`) | unset |

## Seed & Reproduce Click Reference Task

With `pallets/click` cloned (`POST /api/repositories/click/clone`):

```powershell
cd backend
.\.venv\Scripts\python.exe scripts/seed_click_demo.py
```

This verifies the `click.IntRange(step=...)` reference and fault patches with `git apply --check`
in an isolated git worktree, runs `StaticQualityValidator`, packages the Harbor `0.25.0` task
directory under `backend/var/harbor_tasks/click-intrange-step-08b803cf`, and runs `harbor lint`.

## Key API Endpoints

| Method and path | Purpose |
| --- | --- |
| `GET /api/health`, `GET /api/llm/status`, `GET /api/harbor/status` | system, LLM, Harbor 0.25.0, and Docker status |
| `GET /api/repositories/approved`, `POST /api/repositories/{id}/clone`, `POST /api/repositories/{id}/analyze` | allowlisted clone and analysis |
| `POST /api/repositories/{id}/discover`, `GET /api/repositories/{id}/opportunities` | repository-grounded opportunity discovery |
| `GET /api/pipeline/stages`, `POST /api/pipeline/runs`, `GET /api/pipeline/runs` | stage status and pipeline execution |
| `POST /api/tasks/generate`, `GET /api/tasks`, `GET /api/tasks/{id}` | task generation, listing, full detail |
| `POST /api/tasks/{id}/decision`, `POST /api/tasks/{id}/quality` | accept/reject review and quality re-check |
| `POST /api/tasks/{id}/package-harbor`, `POST /api/tasks/{id}/validate` | Harbor packaging + container/Harbor validation |
| `GET /api/tasks/{id}/evidence`, `GET /api/tasks/{id}/evidence/{ev_id}` | SHA-256-verified evidence inspection |
| `GET /api/tasks/{id}/report/export?format=json\|markdown`, `GET /api/evidence/reports` | reproducible report export and history |
