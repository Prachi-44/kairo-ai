# Roadmap

**Phase 0: ground the foundation.** COMPLETED. Git baseline committed, Python venv & pytest
passing, JSON schemas exported, React frontend built and wired via Vite proxy, `pallets/click`
cloned (`08b803cf32ceb2ae6a772c62d5da42757a897d44`) and analyzed (91 files, 2,093 Python symbols).

**Phase 1: verify Harbor v0.25.x.** PARTIAL (CLI & schema verified; live Docker run blocked).
`harbor==0.25.0` installed and inspected; `task.toml` schema (`TaskConfig`), `TaskPaths`,
`Verifier`, `OracleAgent`, `NopAgent`, `harbor lint`, and `JobResult` parser verified. Live
`harbor run --agent oracle / --agent nop` remains blocked until Docker Desktop is started.

**Phase 2: generation.** IMPLEMENTED. Provider-independent `HttpLLMClient` (`gemini`, `openai`,
`openai_compatible`, `anthropic`), grounded discovery & 14-field task generation, 11-check
quality validator with duplicate detection. Live LLM call requires a valid `KAIRO_LLM_API_KEY`.

**Phase 3: environment & validation.** IMPLEMENTED (host-verified via unit tests; Docker blocked
on current host). `EnvironmentGenerator`, `DockerTaskExecutor`, JUnit XML structured parsing,
regression runs, and controlled negative validation implemented and tested.

**Phase 4: breadth and rigor.** NEXT. Add TypeScript (`colinhacks/zod`) and C++
(`open-source-parsers/jsoncpp`) AST/symbol extractors and container test runners; run baseline
coding agents through Harbor to calibrate empirical difficulty and diversity metrics.

**Phase 5: product polish & scale.** IN PROGRESS. 6-screen UI, evidence inspection, and
JSON/Markdown export are complete. Future hardening: SQLite/PostgreSQL persistence, async job
queue for long container builds, and API authentication for multi-user deployment.
