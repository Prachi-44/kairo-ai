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
| Python analysis | Implemented | stdlib `ast`, dependency & context extraction; verified on `pallets/click` |
| TS and C++ analysis | Scaffolded | file inventory only |
| LLM client | Implemented | `HttpLLMClient` (`gemini`, `openai`, `openai_compatible`, `anthropic`) with retries/usage; unit-tested with `MockTransport` (live Gemini key in shell returned HTTP 403) |
| Opportunity discovery | Implemented | repo-grounded source context, symbol refs, related tests, deduplication; unit-tested |
| Task generation | Implemented | 14-field structured `TaskSpec` with source & test context; unit-tested |
| Static quality checks | Implemented | 11 deterministic checks (duplicate detection, scope, consistency, symbol grounding) |
| Solution generation | Implemented | tracks modified/unrelated files; LLM or manual patch |
| Test generation | Implemented | feature/regression/edge/negative tests + traceability |
| Environment (Dockerfile) generation | Not implemented | blocks container execution and Harbor |
| Command runner, worktrees, patches | Implemented | git worktrees, diff tracking; host-side |
| Fail-to-pass & negative validator | Implemented | JUnit XML failure classification, regression & controlled-fault detection; host worktree mode |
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
