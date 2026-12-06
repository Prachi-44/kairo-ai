"""Static quality checks on a TaskSpec.

These checks catch malformed or leaky tasks. They cannot show that a task is solvable or
that its tests are fair; that is the job of the execution and Harbor stages.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from kairo.models import CheckResult, QualityReport, TaskSpec

_DIFF_MARKERS = (re.compile(r"^diff --git ", re.M), re.compile(r"^@@ .* @@", re.M),
                 re.compile(r"^\+\+\+ ", re.M), re.compile(r"^--- a/", re.M))


@dataclass(frozen=True)
class QualityPolicy:
    """Policy thresholds, not measurements. Tune them in one place."""

    min_instruction_chars: int = 200
    max_instruction_chars: int = 8000
    min_acceptance_criteria: int = 3


class StaticQualityValidator:
    def __init__(self, repo_root: Path | None = None, policy: QualityPolicy | None = None) -> None:
        self._root = repo_root
        self._policy = policy or QualityPolicy()

    def validate(self, spec: TaskSpec) -> QualityReport:
        p = self._policy
        n = len(spec.instruction.strip())
        checks = [
            CheckResult(
                check_id="instruction_length",
                passed=p.min_instruction_chars <= n <= p.max_instruction_chars,
                severity="error",
                message=f"instruction has {n} chars; allowed {p.min_instruction_chars}-"
                f"{p.max_instruction_chars}",
            ),
            CheckResult(
                check_id="acceptance_criteria",
                passed=len([c for c in spec.acceptance_criteria if c.strip()])
                >= p.min_acceptance_criteria,
                severity="error",
                message=f"needs at least {p.min_acceptance_criteria} non-empty criteria",
            ),
            CheckResult(
                check_id="no_diff_in_instruction",
                passed=not any(m.search(spec.instruction) for m in _DIFF_MARKERS),
                severity="error",
                message="instruction must not contain diff text (solution leakage)",
            ),
            CheckResult(
                check_id="target_files_declared",
                passed=len(spec.target_files) > 0,
                severity="error",
                message="at least one target file must be declared",
            ),
            CheckResult(
                check_id="target_paths_safe",
                passed=all(_is_safe_relpath(f) for f in spec.target_files),
                severity="error",
                message="target files must be relative paths without '..'",
            ),
        ]
        if self._root is not None:
            missing = [f for f in spec.target_files if not (self._root / f).is_file()]
            checks.append(
                CheckResult(
                    check_id="target_files_exist",
                    passed=not missing,
                    severity="error",
                    message="all target files exist in the checkout"
                    if not missing
                    else f"missing in checkout: {', '.join(missing[:5])}",
                )
            )
        else:
            checks.append(
                CheckResult(
                    check_id="target_files_exist",
                    passed=True,
                    severity="warning",
                    message="skipped: no repository checkout supplied",
                )
            )
        passed = all(c.passed for c in checks if c.severity == "error")
        return QualityReport(task_id=spec.task_id, checks=checks, passed=passed)


def _is_safe_relpath(path: str) -> bool:
    p = Path(path)
    return bool(path) and not p.is_absolute() and ".." not in p.parts
