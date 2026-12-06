# Guidance for AI coding agents working on KAIRO

Read `NEXT_STEPS_FOR_ANTIGRAVITY.md` first, then `docs/IMPLEMENTATION_STATUS.md`.

## Ground rules
1. Truthfulness over polish. Never report a stage as working unless it has run and produced
   real evidence. Update `backend/src/kairo/pipeline/registry.py` when status changes; the
   API and UI display it.
2. No invented Harbor details. Anything about Harbor must be backed by official v0.25.x
   documentation or source. Record the evidence in `docs/HARBOR_INTEGRATION.md` and only then
   change `SPEC_STATUS` in `backend/src/kairo/harbor/spec.py`.
3. No fake metrics, no simulated test results, no hardcoded credentials. Secrets come from
   environment variables (`kairo/config.py`).
4. Extend, do not fork. Add behavior behind the Protocols in `kairo/interfaces.py`. Data
   crossing module boundaries is a Pydantic model in `kairo/models/`.
5. Generated code must never run on the host unsandboxed. `execution/runner.py` is not a
   sandbox.

## Layout
- `backend/src/kairo/` Python package, one folder per pipeline concern.
- `backend/tests/` unit tests; add a test with every behavior change.
- `frontend/` React + Vite + TypeScript; reads only from the backend API.
- `docs/` architecture, status, Harbor notes, roadmap.

## Commands
`make backend-install`, `make test`, `make api`, `make schemas`, `make frontend-install`, `make frontend`.
