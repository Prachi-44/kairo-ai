from datetime import datetime
from enum import StrEnum

from pydantic import Field

from kairo.models.common import ImplementationStatus, KairoModel, utcnow


class PipelineStage(StrEnum):
    REPOSITORY = "repository"
    ANALYSIS = "analysis"
    DISCOVERY = "discovery"
    TASK_GENERATION = "task_generation"
    QUALITY = "quality"
    SOLUTION = "solution"
    TESTS = "tests"
    ENVIRONMENT = "environment"
    EXECUTION = "execution"
    HARBOR_PACKAGING = "harbor_packaging"
    HARBOR_VALIDATION = "harbor_validation"


class StageStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"  # prerequisite missing (for example, no LLM configured)
    NOT_IMPLEMENTED = "not_implemented"
    NOT_RUN = "not_run"


class StageInfo(KairoModel):
    stage: PipelineStage
    description: str
    implementation: ImplementationStatus
    notes: str = ""


class StageResult(KairoModel):
    stage: PipelineStage
    status: StageStatus
    message: str = ""
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None


class PipelineRun(KairoModel):
    run_id: str
    repo_id: str
    created_at: datetime = Field(default_factory=utcnow)
    results: list[StageResult] = Field(default_factory=list)
    task_ids: list[str] = Field(default_factory=list)
