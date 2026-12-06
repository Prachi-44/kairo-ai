# KAIRO Live Demonstration Script (Windows PowerShell)

## Prerequisites
1. Backend virtual environment installed (`backend/.venv` with `harbor==0.25.0`).
2. Frontend dependencies installed (`frontend/node_modules`).
3. Optional for live LLM generation: set `KAIRO_LLM_PROVIDER`, `KAIRO_LLM_MODEL`, and `KAIRO_LLM_API_KEY`.
4. Optional for live container & Harbor `oracle`/`nop` execution: start Docker Desktop.

## Step 1: Start Backend & Frontend
Terminal 1:
```powershell
cd backend
.\.venv\Scripts\python.exe -m kairo
```
Terminal 2:
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5173`.

## Step 2: Repository Selection & Baseline Analysis
1. On **Overview**, verify `pallets/click` is selected, inspect its baseline commit SHA (`08b803cf...`), Harbor `0.25.0` status, and pipeline stages.
2. Open **Repository Explorer**, review language/line counts, directory summary, dependencies (`pyproject.toml`), `src/click/*` modules, public API symbols (`IntRange`, `Command`, `Option`), and 59 existing test files.

## Step 3: Task Factory, Task Details & Quality Inspection
1. On **Task Factory**, inspect `Add step parameter validation to click.IntRange` (`click-intrange-step-08b803cf`) — or click **Discover Opportunities** / **Generate Task** when `KAIRO_LLM_API_KEY` is configured.
2. Click **Quality** to inspect all 11 deterministic checks (clarity, repository relevance, target-file existence, scope, consistency, duplicate detection, symbol grounding).
3. Open **Task Details** to inspect the problem statement, existing vs. required behavior, acceptance criteria, edge/negative cases, the `src/click/types.py` unified diff, and requirement-to-test traceability.

## Step 4: Validation Center & Harbor 0.25.0 Packaging
1. Open **Validation Center**.
2. Click **Package & Lint Harbor Task** to generate/verify the Harbor `0.25.0` bundle (`task.toml`, `instruction.md`, `environment/Dockerfile`, `solution/solve.sh`, `tests/test.sh`) and confirm `harbor lint` passes with 0 findings.
3. With Docker Desktop running, click **Run Container + Harbor Validation** to execute baseline (fail), reference solution (pass), regression suite (`test_IntRange.py`, `test_info_dict.py`), negative fault detection (`FAULT_PATCH`), and Harbor `oracle`/`nop` agents. (When Docker Desktop is stopped, KAIRO truthfully reports the Docker daemon blocker.)

## Step 5: Evidence Center & Export
1. Open **Evidence Center** to view validation verdicts, SHA-256 integrity verification, and raw command payloads.
2. Click **Download JSON Report** or **Download Markdown Report** for an offline, reproducible audit bundle.
