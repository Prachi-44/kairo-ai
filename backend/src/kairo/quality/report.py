from __future__ import annotations

from typing import Literal

from kairo.models import ExecutionValidation, QualityReport, ValidationReport
from kairo.models.validation import HarborValidation


def build_report(
    task_id: str,
    quality: QualityReport | None,
    execution: ExecutionValidation | None,
    harbor: HarborValidation | None,
) -> ValidationReport:
    """A task is 'passed' only with quality, execution AND Harbor evidence all passing."""
    parts = [quality, execution, harbor]
    verdict: Literal["passed", "failed", "incomplete"]
    if any(p is not None and p.passed is False for p in parts):
        verdict = "failed"
    elif all(p is not None and p.passed is True for p in parts):
        verdict = "passed"
    else:
        verdict = "incomplete"
    return ValidationReport(
        task_id=task_id, quality=quality, execution=execution, harbor=harbor, verdict=verdict
    )
