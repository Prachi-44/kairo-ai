# Implementation status

Definitions. **Implemented**: functional code with unit tests written. **Scaffolded**:
interfaces and partial logic, or code that has never run against its real counterpart.
**Not implemented**: absent.

**Nothing has been executed in the authoring environment** (no dependencies could be
installed). "Implemented" therefore means "written and awaiting first test run".

| Area | Status | Notes |
| --- | --- | --- |
| Config, logging, exceptions | Implemented | env-only settings |
| Typed models | Implemented | schemas export via `scripts/export_schemas.py` |
| Repository allowlist and clone | Implemented | not run against GitHub |
| Python analysis | Implemented | stdlib `ast`; Python only |
| TS and C++ analysis | Scaffolded | file inventory only |
| LLM client | Not implemented | `NotConfiguredLLMClient` raises |
| Opportunity discovery | Scaffolded | needs LLM adapter |
| Task generation | Scaffolded | needs LLM adapter |
| Static quality checks | Implemented | structural only |
| Solution generation | Scaffolded | needs LLM adapter |
| Test generation | Scaffolded | needs LLM adapter |
| Environment (Dockerfile) generation | Not implemented | blocks later stages |
| Command runner, worktrees, patches | Implemented | host-side, no sandbox |
| Fail-to-pass validator | Scaffolded | exit-code inference; never run |
| Evidence store | Implemented | SHA-256 per payload |
| Harbor task writer | Scaffolded | layout provisional |
| Harbor CLI wrapper | Scaffolded | no result parsing |
| Validation report | Implemented | verdict needs all three evidence kinds |
| Pipeline orchestrator | Implemented | stops at ENVIRONMENT |
| FastAPI app | Implemented | no auth, synchronous runs |
| React dashboard | Scaffolded | not installed or built here; reads API only |
| Persistence | Scaffolded | JSON files, single process |
| Auth, background jobs | Not implemented | |

## Known limitations

- Baseline "tests fail" is inferred from a non-zero exit code, which also happens on a
  broken environment.
- No difficulty, diversity or reward-hacking analysis exists yet.
- Quality checks cannot establish that a task is solvable or its tests fair.
