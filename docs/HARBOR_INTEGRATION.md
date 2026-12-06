# Harbor v0.25.x integration

**Status: provisional (CLI and schema verified against `harbor==0.25.0`; live Docker `oracle`/`nop` run blocked by stopped Docker Desktop daemon).**

`harbor==0.25.0` was installed in `backend/.venv` and inspected directly against its CLI and Python source modules.

## Verified against `harbor==0.25.0`

| Contract | Evidence in `harbor==0.25.0` | Status |
| --- | --- | --- |
| CLI version | `harbor --version` outputs `0.25.0` | Verified |
| Task init & lint | `harbor init --task <org/name> --verifier-mode shared` and `harbor lint <task_dir> --json` executed cleanly | Verified |
| Task folder layout | `task.toml`, `instruction.md`, `environment/Dockerfile`, `tests/test.sh`, `solution/solve.sh` (`harbor/models/task/paths.py`) | Verified |
| `task.toml` schema | `schema_version = "1.4"`, `[task]`, `[metadata]`, `[verifier]` (`environment_mode`, `timeout_sec`), `[agent]` (`user`, `timeout_sec`), `[environment]` (`network_mode`, `os`, `cpus`, `memory_mb`, `workdir`) validated via `TaskConfig.model_validate_toml` (`harbor/models/task/config.py`) | Verified |
| Verifier contract | Uploads `tests/` to `/tests`, runs `/tests/test.sh` from `workdir`, reads `/logs/verifier/reward.txt` or `reward.json` (`harbor/verifier/verifier.py`, `harbor/models/trial/paths.py`) | Verified |
| Oracle & Nop agents | `OracleAgent` uploads `solution/` to `/solution` and executes `/solution/solve.sh`; `NopAgent` is a no-op (`harbor/agents/oracle.py`, `harbor/agents/nop.py`) | Verified |
| Result JSON format | `harbor run ... --jobs-dir <dir> --job-name <name>` writes `<dir>/<name>/result.json` (`JobResult` with `trial_results[0].verifier_result.rewards` & `exception_info`) | Verified |

## Current environment blocker

Live execution of `harbor run --agent oracle --env docker` and `--agent nop` could not run yet because the Windows Docker daemon service (`com.docker.service`) is `Stopped` (`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`).

Per `AGENTS.md` and `docs/HARBOR_INTEGRATION.md`, `SPEC_STATUS` in `backend/src/kairo/harbor/spec.py` remains `"provisional"` until Docker Desktop is running and real `--agent oracle` and `--agent nop` outputs are captured.
