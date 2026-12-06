# Architecture

## Pipeline

```text
 approved repo ──► clone/pin ──► analyze ──► discover ──► generate task ──► quality + dedup
   (allowlist)      commit        profile     grounded     14-field Spec     11 checks
                                                                                  │
   Harbor validate ◄── Harbor package ◄── Docker execute ◄── environment ◄────────┤
   oracle / nop        task.toml + lint   baseline/sol/      Dockerfile           │
   JobResult parse     0.25.0 layout      regression/fault   non-root kairo       │
                                          + JUnit XML        solution + tests ◄───┘
        every command result ──► EvidenceStore (JSON + SHA-256) ──► ValidationReport
```

Stages run in order and stop at the first one that cannot complete. The orchestrator records
each outcome (`completed`, `failed`, `blocked`, `not_implemented`, `not_run`) and never skips
or fakes a stage.

## Principles

- **Typed seams.** Modules talk through Pydantic models (`models/`) and Protocols
  (`interfaces.py`). Implementations never import each other's internals.
- **Evidence over assertion.** `ValidationReport.verdict` is `passed` only when quality,
  container execution (including fail-to-pass, regression, and negative fault detection), and
  Harbor validation all pass; missing evidence yields `incomplete`.
- **Structured test classification.** `execution/junit.py` parses JUnit XML to separate
  genuine `assertion_failure` from `discovery_failure`, `dependency_failure`,
  `environment_failure`, `timeout`, and `infrastructure_failure`.
- **Measured facts only.** `RepositoryProfile` holds counts, dependencies, modules, tests,
  and AST symbols read from disk. There are no fabricated scores or percentages.
- **Explicit status.** `pipeline/registry.py` is the single source of truth rendered by API and UI.

## Modules

| Module | Responsibility |
| --- | --- |
| `config` | environment-based `Settings`; secrets excluded from `repr` |
| `exceptions` | `KairoError` tree mapped to stable API HTTP status codes |
| `repositories` | allowlist, URL normalization, clone/fetch, SHA validation |
| `analyzer` | file/dir inventory, dependencies, test discovery, Python AST symbols, bounded source context |
| `llm` | `HttpLLMClient` (`gemini`, `openai`, `openai_compatible`, `anthropic`), grounded prompts, parsers |
| `tasks` | `LLMOpportunityDiscoverer`, `LLMTaskGenerator` with path/symbol/test grounding & dedup |
| `quality` | `StaticQualityValidator` (11 checks + duplicate detection), `build_report`, Markdown export |
| `solutions`, `testgen` | LLM-backed patch/test drafting, modified/unrelated file tracking, traceability |
| `environment` | `EnvironmentGenerator` producing pinned non-root Dockerfiles |
| `execution` | `CommandRunner`, `WorkspaceManager`, `junit` parser, `DockerTaskExecutor`, `HostExecutionValidator` |
| `evidence` | `FileEvidenceStore` with SHA-256 verification and payload retrieval |
| `harbor` | `spec` (`harbor==0.25.0`), `HarborTaskWriter` (`TaskConfig` validated), `HarborCli` (`lint`, `run`, `JobResult`) |
| `pipeline` | stage registry, `PipelineOrchestrator` |
| `api` | FastAPI app, routes across all 6 UI screens, error mapping |
| `frontend` | 6-screen React dashboard: Overview, Repository Explorer, Task Factory, Task Details, Validation Center, Evidence Center |

## Trust boundaries

- Repository content and LLM output are untrusted. Paths from the LLM are checked for
  traversal before any write (`testgen`, `execution/workspace`, `quality`).
- `DockerTaskExecutor` runs untrusted task code inside ephemeral `--rm --network=none`
  containers as non-root user `kairo`, with `--cap-drop=ALL`, `--security-opt=no-new-privileges:true`,
  CPU/memory/PID limits, and no `KAIRO_*` environment variables. It never silently falls back to
  unsafe host execution when Docker is unavailable.
- `CommandRunner` strips `KAIRO_*` variables from all child subprocess environments.
- The API binds to `127.0.0.1` for local use without authentication; do not expose publicly as-is.
