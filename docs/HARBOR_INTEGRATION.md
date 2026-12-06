# Harbor v0.25.x integration

**Status: provisional.** Harbor 0.25.0 exists on PyPI (`harbor`, from
`github.com/harbor-framework/harbor`). The official v0.25.x specification was **not**
read directly while building this starter. What follows was gathered from secondary sources
and must be verified before it is trusted.

## What KAIRO currently assumes

| Assumption | Source | Confidence |
| --- | --- | --- |
| Task folder holds `task.toml`, `instruction.md`, `environment/Dockerfile`, `tests/test.sh`, `solution/solve.sh` | NVIDIA NeMo Gym task-folder docs; IQuestLab/RepoFactory README (Harbor-run tasks) | secondary |
| `task.toml` starts with `schema_version = "1.4"` and has `[task]` with `name` | harbor-framework/harbor `main` adapter guide; NeMo Gym docs | `main` branch, not a v0.25.x tag |
| Verifier writes a number to `/logs/verifier/reward.txt`; `tests/` appears at `/tests` | NeMo Gym docs | secondary, about NeMo Gym's runner |
| `harbor --version`, `harbor run --path <task> --agent oracle --env docker`, `--agent nop` | RepoFactory README | secondary |
| Task name form `org/name` | NeMo Gym docs, Harbor adapter guide | unclear |

These live in `backend/src/kairo/harbor/spec.py`, and the task folder writer emits only
them. Resources, timeouts, `docker_image` and every other `task.toml` field are deliberately
not generated; `HarborTaskWriter.package(..., extra_toml=...)` accepts them verbatim once
verified.

## What is not known

Official field names and defaults for v0.25.x, where solution files are uploaded in the
sandbox, the working directory contract between `environment/` and `tests/`, how
`harbor run` reports results (stdout, job directory, files), exit-code semantics, and
whether dataset-level metadata (`dataset.toml`) is required for submission.

## Verification checklist for Antigravity

1. Install `harbor>=0.25,<0.26`; run `harbor --version` and `harbor --help`.
2. Read the official docs for that version, or the repository at the tag matching the
   installed version. Prefer `harbor task init` (or the equivalent command in that version)
   to generate a reference task and diff it against KAIRO's output.
3. Correct `harbor/spec.py`, `harbor/adapter.py` and `tests/test_harbor.py` to match.
4. Run a hand-written trivial task with `--agent oracle` and `--agent nop`; record real
   outputs under `docs/harbor_evidence/`.
5. Implement result parsing in `harbor/cli.py` and make `HarborValidation.passed` decisive.
6. Set `SPEC_STATUS = "verified"` and list the official sources here, in the same commit.

Until step 6, the UI shows the specification as unverified and no task can reach a `passed`
verdict (Harbor evidence is required and is currently undecided).
