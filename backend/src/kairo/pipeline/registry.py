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
    StageInfo(stage=P.SOLUTION, implementation=S.SCAFFOLDED,
              description="Reference solution generation",
              notes="Needs an LLM provider adapter; patch applicability checked in execution."),
    StageInfo(stage=P.TESTS, implementation=S.SCAFFOLDED,
              description="Test generation",
              notes="Needs an LLM provider adapter."),
    StageInfo(stage=P.ENVIRONMENT, implementation=S.NOT_IMPLEMENTED,
              description="Per-task Dockerfile and dependency setup",
              notes="Blocks execution and Harbor packaging."),
    StageInfo(stage=P.EXECUTION, implementation=S.SCAFFOLDED,
              description="Fail-to-pass validation on a git worktree",
              notes="Code written, never run against a live repository. Host-side, no sandbox."),
    StageInfo(stage=P.HARBOR_PACKAGING, implementation=S.SCAFFOLDED,
              description="Write a Harbor 0.25.x task folder",
              notes="Layout is PROVISIONAL: not verified against official v0.25.x docs."),
    StageInfo(stage=P.HARBOR_VALIDATION, implementation=S.SCAFFOLDED,
              description="Run Harbor oracle and nop agents, capture evidence",
              notes="Result parsing not implemented; verdict stays undecided."),
]
