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


TestOutcomeKind = Literal[
    "passed",
    "assertion_failure",
    "discovery_failure",
    "dependency_failure",
    "environment_failure",
    "timeout",
    "infrastructure_failure",
]


class TestCaseOutcome(KairoModel):
    name: str
    classname: str = ""
    status: Literal["passed", "failed", "error", "skipped"]
    message: str = ""
    duration_sec: float = 0.0


class TestRunSummary(KairoModel):
    total: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    classification: TestOutcomeKind
    cases: list[TestCaseOutcome] = Field(default_factory=list)
    failure_messages: list[str] = Field(default_factory=list)


class NegativeValidationResult(KairoModel):
    task_id: str
    fault_description: str
    faulty_patch: str = ""
    tests_executed: int = 0
    exit_code: int | None = None
    outcome_classification: TestOutcomeKind
    failed_assertions: list[str] = Field(default_factory=list)
    fault_detected: bool = False
    command_evidence: CommandEvidence | None = None
    evidence_id: str | None = None


class ExecutionValidation(KairoModel):
    task_id: str
    baseline: CommandEvidence | None = None  # tests alone, base commit
    with_solution: CommandEvidence | None = None  # tests plus reference patch
    regression: CommandEvidence | None = None  # existing repo regression suite
    baseline_parsed: TestRunSummary | None = None
    solution_parsed: TestRunSummary | None = None
    regression_parsed: TestRunSummary | None = None
    negative_validation: NegativeValidationResult | None = None
    baseline_fails: bool | None = None
    solution_passes: bool | None = None
    regression_passes: bool | None = None
    execution_mode: str = "host_worktree"  # "docker_sandbox" or "harbor" when isolated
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


class TaskDecision(KairoModel):
    task_id: str
    decision: Literal["accepted", "rejected"]
    notes: str = ""
    decided_at: datetime = Field(default_factory=utcnow)


class ValidationReport(KairoModel):
    task_id: str
    quality: QualityReport | None = None
    execution: ExecutionValidation | None = None
    harbor: HarborValidation | None = None
    verdict: Literal["passed", "failed", "incomplete"]
    generated_at: datetime = Field(default_factory=utcnow)
