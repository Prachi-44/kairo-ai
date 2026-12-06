# Roadmap

**Phase 0: ground the foundation.** Run the test suite, fix first-run failures, export
schemas, install frontend, clone and analyze `pallets/click` end to end.

**Phase 1: verify Harbor.** Complete `docs/HARBOR_INTEGRATION.md` checklist; hand-built
task passes oracle and fails nop under real Harbor 0.25.x.

**Phase 2: generation.** Add an LLM provider adapter. Produce a task, reference patch and
tests for click. Reject tasks whose patch does not apply or whose tests do not fail first.

**Phase 3: environment and validation.** Environment generator (Dockerfile, dependencies).
Replace host execution with container execution. Structured test result parsing. Harbor
packaging and result parsing end to end; first task reaches a real `passed` verdict.

**Phase 4: breadth and rigor.** Multiple tasks per repository. Difficulty and diversity
signals derived from measured outcomes (for example, runs of a baseline agent through Harbor).
Checks for tests that pass trivially or leak the solution. Add TypeScript (zod) and C++
(jsoncpp) analyzers and runners.

**Phase 5: product polish.** Persistent database, background jobs, auth, task detail and
evidence views in the UI, export of task datasets, CI.
