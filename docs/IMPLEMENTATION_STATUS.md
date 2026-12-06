# Implementation status

Definitions. **Implemented**: functional code with passing tests and/or verified execution.
**Scaffolded**: interfaces and partial logic, or awaiting live runtime prerequisite (e.g. Docker daemon).
**Not implemented**: absent.

| Area | Status | Notes |
| --- | --- | --- |
| Config, logging, exceptions | Implemented | env-only settings + optional `KAIRO_LLM_BASE_URL` / timeout / retries |
| Typed models & JSON schemas | Implemented | 11 JSON schemas exported via `scripts/export_schemas.py` |
| Repository allowlist and clone | Implemented | verified against GitHub (`pallets/click` @ `08b803cf32ce`) |
| Python analysis | Implemented | stdlib `ast`, dependency & context extraction; verified on `pallets/click` (2,093 symbols) |
| TS and C++ analysis | Scaffolded | file/dependency inventory only; no symbol extraction yet |
| LLM client | Implemented | `HttpLLMClient` (`gemini`, `openai`, `openai_compatible`, `anthropic`) with retries/usage; unit-tested with `MockTransport` (live ambient Gemini key returned HTTP 403) |
| Opportunity discovery | Implemented | repo-grounded source context, symbol refs, related tests, deduplication; unit-tested |
| Task generation | Implemented | 14-field structured `TaskSpec` with source & test context; unit-tested |
| Static quality checks | Implemented | 11 deterministic checks (duplicate detection, scope, consistency, symbol grounding, suggestions) |
| Solution generation | Implemented | tracks `modified_files` and `unrelated_files`; unit-tested |
| Test generation | Implemented | feature/regression/edge/negative tests + traceability; unit-tested |
| Environment (Dockerfile) generation | Implemented | non-root `EnvironmentGenerator` for `click`, `zod`, `jsoncpp` |
| Command runner, worktrees, patches | Implemented | git worktrees, diff tracking; `DockerTaskExecutor` enforces `--network=none`, non-root |
| Fail-to-pass & negative validator | Implemented | JUnit XML failure classification, regression & controlled-fault detection; unit-tested on temp git repo; Docker daemon stopped on current host |
| Evidence store & report export | Implemented | SHA-256 verification, payload retrieval, JSON & Markdown report export |
| Harbor task writer | Implemented | `harbor==0.25.0` `TaskConfig` & `harbor lint` verified on Click demo task; `SPEC_STATUS` stays `provisional` until live Docker run |
| Harbor CLI wrapper | Scaffolded | `harbor==0.25.0` CLI, lint, and `JobResult` parser implemented; live `oracle`/`nop` run blocked by stopped Docker Desktop daemon |
| Validation report | Implemented | `passed` requires quality, execution, and Harbor all passing |
| Pipeline orchestrator | Implemented | all 11 stages wired; marks missing LLM or stopped Docker as `blocked` honestly |
| FastAPI app & routes | Implemented | full REST API for repos, discovery, tasks, quality, decisions, Harbor, evidence, export |
| React dashboard | Implemented | 6 functional screens (Overview, Repository Explorer, Task Factory, Task Details, Validation Center, Evidence Center); typechecked & built |
| Persistence | Scaffolded | single-process JSON files (`JsonStore`) |
| Auth, background jobs | Not implemented | localhost development mode only |

## Verified environment blockers on this machine

1. **Docker Desktop daemon stopped**: `com.docker.service` is `Stopped` (`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`), blocking live `DockerTaskExecutor` and `harbor run --env docker --agent oracle / --agent nop`.
2. **Live LLM API key**: `KAIRO_LLM_*` env vars are unset by default; testing with the shell's ambient `GEMINI_API_KEY` returned HTTP `403 PERMISSION_DENIED` on `generativelanguage.googleapis.com`.
