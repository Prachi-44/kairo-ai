# Architecture

## Pipeline

```
 approved repo ──► clone/pin ──► analyze ──► discover ──► generate task ──► static quality
   (allowlist)      commit        profile     opportunity     TaskSpec         QualityReport
                                                                                  │
     Harbor validate ◄── Harbor package ◄── execute (fail→pass) ◄── environment ◄─┤
     oracle / nop        task folder         worktrees              Dockerfile    │
                                                                    solution ◄────┤
                                                                    tests ◄───────┘
        every command result ──► EvidenceStore (JSON + SHA-256) ──► ValidationReport
```

Stages run in order and stop at the first one that cannot complete. The orchestrator records
each outcome (`completed`, `failed`, `blocked`, `not_implemented`, `not_run`) and never skips
or fakes a stage.

## Principles

- **Typed seams.** Modules talk through Pydantic models (`models/`) and Protocols
  (`interfaces.py`). Implementations never import each other's internals.
- **Evidence over assertion.** A verdict is derived from recorded command output.
  `ValidationReport.verdict` is `passed` only when quality, execution and Harbor all passed;
  missing evidence yields `incomplete`.
- **Measured facts only.** `RepositoryProfile` holds counts and symbols read from disk. There
  are no scores, difficulty ratings or quality percentages.
- **Explicit status.** `pipeline/registry.py` is the one place that says what is built; the
  API and UI render it.
- **Small dependency set.** FastAPI, Uvicorn, Pydantic. Configuration is a frozen dataclass
  reading `os.environ`; the JSON store replaces a database until one is needed.

## Modules

| Module | Responsibility |
| --- | --- |
| `config` | environment-based `Settings`; secrets excluded from `repr` |
| `exceptions` | `KairoError` tree with stable `code` values mapped to HTTP statuses |
| `repositories` | allowlist, URL normalization, clone/fetch, SHA validation |
| `analyzer` | file inventory, test-file detection, Python symbols via `ast` |
| `llm` | `LLMClient` seam, prompt builders, JSON/diff extraction and validation |
| `tasks` | `LLMOpportunityDiscoverer`, `LLMTaskGenerator` |
| `quality` | `StaticQualityValidator`, `build_report` |
| `solutions`, `testgen` | LLM-backed patch and test drafting with path safety |
| `execution` | `CommandRunner`, `WorkspaceManager` (git worktrees), `HostExecutionValidator` |
| `evidence` | `FileEvidenceStore` with SHA-256 verification |
| `harbor` | `spec` (what is known), `HarborTaskWriter`, `HarborCli` |
| `pipeline` | stage registry, `PipelineOrchestrator` |
| `api` | FastAPI app, routes, error mapping |

## Trust boundaries

- Repository content and LLM output are untrusted. Paths from the LLM are checked for
  traversal before any write (`testgen`, `execution/workspace`, `quality`).
- `CommandRunner` is not a sandbox. It strips `KAIRO_*` variables from child environments so
  the LLM key is not exposed, but generated code must still only run in an isolated
  environment. Host execution exists for development and is flagged as such.
- Git inputs: commit SHAs are validated by regex; URLs must match the allowlist.
- The API binds to localhost, has no authentication, and runs long operations synchronously.
  Do not expose it as is.
