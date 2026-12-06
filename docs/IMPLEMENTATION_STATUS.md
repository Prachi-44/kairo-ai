# Implementation status

Definitions. **Implemented**: functional code with unit tests written. **Scaffolded**:
interfaces and partial logic, or code that has never run against its real counterpart.
**Not implemented**: absent.

**Milestone 1 baseline verified on Windows:** 51/51 backend unit tests passed, 11 JSON schemas
exported to `schemas/`, frontend dependencies installed and built (`tsc --noEmit && vite build`),
FastAPI + Vite proxy verified, and `pallets/click` cloned (`08b803cf32ceb2ae6a772c62d5da42757a897d44`)
and analyzed (91 Python files, 30,484 lines, 2,093 Python symbols, 59 test files, 0 parse errors).

| Area | Status | Notes |
| --- | --- | --- |
| Config, logging, exceptions | Implemented | env-only settings; unit tests passing |
| Typed models | Implemented | schemas export via `scripts/export_schemas.py` |
| Repository allowlist and clone | Implemented | verified against GitHub (`pallets/click`) |
| Python analysis | Implemented | stdlib `ast`; verified on `pallets/click` (2,093 symbols) |
| TS and C++ analysis | Scaffolded | file inventory only |
| LLM client | Not implemented | `NotConfiguredLLMClient` raises |
| Opportunity discovery | Scaffolded | needs LLM adapter |
| Task generation | Scaffolded | needs LLM adapter |
| Static quality checks | Implemented | structural only; unit tests passing |
| Solution generation | Scaffolded | needs LLM adapter |
| Test generation | Scaffolded | needs LLM adapter |
| Environment (Dockerfile) generation | Not implemented | blocks later stages |
| Command runner, worktrees, patches | Implemented | host-side, no sandbox; unit tests passing |
| Fail-to-pass validator | Scaffolded | exit-code inference; never run |
| Evidence store | Implemented | SHA-256 per payload; unit tests passing |
| Harbor task writer | Scaffolded | layout provisional; unit tests passing |
| Harbor CLI wrapper | Scaffolded | no result parsing; `harbor` not yet installed |
| Validation report | Implemented | verdict needs all three evidence kinds |
| Pipeline orchestrator | Implemented | stops at DISCOVERY without LLM adapter |
| FastAPI app | Implemented | no auth, synchronous runs; live endpoints verified |
| React dashboard | Scaffolded | installed, typechecked, built, and proxied to API |
| Persistence | Scaffolded | JSON files, single process |
| Auth, background jobs | Not implemented | |

## Known limitations

- Baseline "tests fail" is inferred from a non-zero exit code, which also happens on a
  broken environment.
- No difficulty, diversity or reward-hacking analysis exists yet.
- Quality checks cannot establish that a task is solvable or its tests fair.
