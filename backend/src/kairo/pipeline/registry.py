"""Single source of truth for what is and is not built. The API and UI read this list."""

from kairo.models import ImplementationStatus as S
from kairo.models import PipelineStage as P
from kairo.models import StageInfo

STAGE_REGISTRY: list[StageInfo] = [
    StageInfo(stage=P.REPOSITORY, implementation=S.IMPLEMENTED,
              description="Allowlisted clone and commit pinning",
              notes="Verified against GitHub (pallets/click @ 08b803cf32ce)."),
    StageInfo(stage=P.ANALYSIS, implementation=S.IMPLEMENTED,
              description="Language inventory and Python symbol index",
              notes="Python only (verified on pallets/click: 91 files, 2093 symbols). TypeScript and C++ get a file inventory, no symbols."),
    StageInfo(stage=P.DISCOVERY, implementation=S.IMPLEMENTED,
              description="Repository-grounded feature opportunity discovery",
              notes="Grounded in source context, symbol refs, and related tests; requires valid KAIRO_LLM_API_KEY for live calls."),
    StageInfo(stage=P.TASK_GENERATION, implementation=S.IMPLEMENTED,
              description="Structured task specification generation",
              notes="Generates 14-field TaskSpec grounded in target files and tests; requires valid KAIRO_LLM_API_KEY for live calls."),
    StageInfo(stage=P.QUALITY, implementation=S.IMPLEMENTED,
              description="Deterministic quality and duplicate checks",
              notes="11 deterministic checks including duplicate detection, scope, consistency, and symbol grounding."),
    StageInfo(stage=P.SOLUTION, implementation=S.IMPLEMENTED,
              description="Reference solution generation",
              notes="Tracks modified/unrelated files; requires valid KAIRO_LLM_API_KEY for LLM generation or manual patch."),
    StageInfo(stage=P.TESTS, implementation=S.IMPLEMENTED,
              description="Independent test generation",
              notes="Generates feature, regression, edge, negative tests with requirement traceability."),
    StageInfo(stage=P.ENVIRONMENT, implementation=S.IMPLEMENTED,
              description="Per-task Dockerfile and non-root environment setup",
              notes="Generates pinned Dockerfiles (click, zod, jsoncpp) with non-root user kairo."),
    StageInfo(stage=P.EXECUTION, implementation=S.IMPLEMENTED,
              description="Sandboxed fail-to-pass, regression, and negative validation",
              notes="DockerTaskExecutor (--network=none, non-root, JUnit XML) + HostExecutionValidator; Docker execution blocked while Docker Desktop daemon is stopped."),
    StageInfo(stage=P.HARBOR_PACKAGING, implementation=S.IMPLEMENTED,
              description="Write and lint a Harbor 0.25.0 task folder",
              notes="Verified against harbor==0.25.0 TaskConfig & `harbor lint`. SPEC_STATUS remains provisional until live oracle/nop Docker run succeeds."),
    StageInfo(stage=P.HARBOR_VALIDATION, implementation=S.SCAFFOLDED,
              description="Run Harbor oracle and nop agents, parse JobResult",
              notes="JobResult parser and CLI integration implemented; live Docker run blocked while Docker Desktop daemon is stopped."),
]
