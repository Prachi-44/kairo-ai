# Next steps for Antigravity

This starter was generated without network access. The code compiles (`python -m compileall`),
but **no test has been run, the frontend has not been installed or built, and nothing has been
tried against GitHub, Docker or Harbor.** Treat every "implemented" label as "written, with
tests, awaiting first run".

## 1. Commands to run first

```bash
git init && git add -A && git commit -m "Import KAIRO starter"   # baseline before any change

cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -x                        # expect to fix some first-run failures
python scripts/export_schemas.py ../schemas
python -m kairo &                          # then: curl localhost:8000/api/health
curl -X POST localhost:8000/api/repositories/click/clone -H 'Content-Type: application/json' -d '{}'
curl -X POST localhost:8000/api/repositories/click/analyze

cd ../frontend && npm install && npm run typecheck && npm run build

pip install "harbor>=0.25,<0.26" && harbor --version
```

Then work through `docs/HARBOR_INTEGRATION.md` before touching any Harbor code.

## 2. What is already implemented

Written with unit tests (unrun): configuration, exception hierarchy, logging, typed models,
approved-repository allowlist and git checkout, Python repository analysis, LLM response
parsing, static task quality checks, validation report assembly (never "passed" without
execution and Harbor evidence), subprocess runner with captured evidence, git worktree and
patch handling, hashed evidence store, JSON store, FastAPI app and routes, stage registry,
pipeline orchestrator, React dashboard.

## 3. What is only scaffolded

- Opportunity discovery, task, solution and test generation: prompts and validated parsing
  exist; there is **no LLM provider adapter**, so they cannot produce output yet.
- Host execution validator (`execution/validator.py`): real logic, never run. Infers test
  failure from a non-zero exit code, cannot tell an assertion failure from a broken
  environment, and runs on the host without a sandbox.
- Harbor task writer and CLI wrapper: use a **provisional** layout (`harbor/spec.py`) taken
  from secondary sources. Result parsing is not implemented, so Harbor validation returns an
  undecided verdict.
- TypeScript (zod) and C++ (jsoncpp): file inventory only, no symbol extraction.

## 4. What remains to be implemented

1. LLM provider adapter in `llm/client.py` (key from `KAIRO_LLM_API_KEY`).
2. Environment stage: per-task Dockerfile and dependency setup (blocks execution and Harbor).
3. Verify Harbor v0.25.x against official docs or the v0.25.x source tag; correct
   `harbor/spec.py`, the writer and its tests; then set `SPEC_STATUS = "verified"`.
4. Parse Harbor results; decide oracle and nop verdicts from real output.
5. Structured test-result parsing (for example JUnit XML) to replace exit-code inference.
6. Sandboxed execution for LLM-generated code (Harbor container or equivalent).
7. TypeScript and C++ analyzers and test runners for zod and jsoncpp.
8. Task difficulty and diversity measurement from real validation runs, never from guesses.
9. Persistence beyond JSON files, background job execution for long runs, authentication if
   exposed beyond localhost.
10. Frontend: task detail, evidence viewer, validation report view.

## 5. Continuing without overwriting existing work

- Commit the import first, then work on branches.
- Add behavior by implementing the Protocols in `interfaces.py` in new files; wire them in
  `services.py` and `pipeline/orchestrator.py`. Do not regenerate or replace modules.
- Change a model only together with its tests; rerun `make schemas`. The Pydantic models are
  the single source of truth, and `schemas/` is generated output.
- When a stage becomes real, update `pipeline/registry.py` and `docs/IMPLEMENTATION_STATUS.md`
  in the same commit, and say what evidence supports the new status.
- Never mark Harbor `verified` without recording the official source in
  `docs/HARBOR_INTEGRATION.md`.
- Do not add dependencies without a stated reason; the runtime set is FastAPI, Uvicorn and
  Pydantic, on purpose.
