from datetime import datetime
from typing import Literal

from pydantic import Field

from kairo.models.common import KairoModel, utcnow
from kairo.models.evidence import CommandEvidence


class CheckResult(KairoModel):
    check_id: str
    passed: bool
    severity: Literal["error", "warning"]
    message: str


class QualityReport(KairoModel):
    task_id: str
    checks: list[CheckResult]
    passed: bool  # True when no error-severity check failed
    suggestions: list[str] = Field(default_factory=list)
    duplicate_of: str | None = None
    scope: str = "static and repository-grounded checks; execution proves solvability"


class ExecutionValidation(KairoModel):
    task_id: str
    baseline: CommandEvidence | None = None  # tests alone, base commit
    with_solution: CommandEvidence | None = None  # tests plus reference patch
    baseline_fails: bool | None = None
    solution_passes: bool | None = None
    passed: bool = False
    notes: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class HarborValidation(KairoModel):
    task_id: str
    spec_status: str  # "provisional" until the spec is verified against official docs
    harbor_version_output: str | None = None
    oracle_run: CommandEvidence | None = None
    nop_run: CommandEvidence | None = None
    passed: bool | None = None  # None: result parsing is not implemented, so undecided
    notes: list[str] = Field(default_factory=list)


class ValidationReport(KairoModel):
    task_id: str
    quality: QualityReport | None = None
    execution: ExecutionValidation | None = None
    harbor: HarborValidation | None = None
    verdict: Literal["passed", "failed", "incomplete"]
    generated_at: datetime = Field(default_factory=utcnow)
