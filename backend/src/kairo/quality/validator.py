"""Deterministic repository-grounded quality checks on a TaskSpec.

Checks clarity, repository relevance, feasibility, testability, completeness, uniqueness,
internal consistency, scope, existing-feature overlap, and acceptance-criteria coverage.
Never fabricates quality percentages or replaces execution validation.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from kairo.models import CheckResult, QualityReport, RepositoryProfile, TaskSpec
from kairo.tasks.generator import title_similarity

_DIFF_MARKERS = (
    re.compile(r"^diff --git ", re.MULTILINE),
    re.compile(r"^@@ .* @@", re.MULTILINE),
    re.compile(r"^\+\+\+ ", re.MULTILINE),
    re.compile(r"^--- a/", re.MULTILINE),
)


@dataclass(frozen=True)
class QualityPolicy:
    """Policy thresholds, not measurements. Tune them in one place."""

    min_instruction_chars: int = 200
    max_instruction_chars: int = 8000
    min_acceptance_criteria: int = 3
    max_target_files: int = 8
    duplicate_similarity_threshold: float = 0.75
    require_structured: bool = False


class StaticQualityValidator:
    def __init__(
        self,
        repo_root: Path | None = None,
        policy: QualityPolicy | None = None,
        *,
        existing_tasks: Sequence[TaskSpec] = (),
        profile: RepositoryProfile | None = None,
    ) -> None:
        self._root = repo_root
        self._policy = policy or QualityPolicy()
        self._existing = list(existing_tasks)
        self._profile = profile

    def validate(self, spec: TaskSpec) -> QualityReport:
        p = self._policy
        n = len(spec.instruction.strip())
        non_empty_criteria = [c.strip() for c in spec.acceptance_criteria if c.strip()]
        distinct_criteria = {c.lower() for c in non_empty_criteria}

        checks: list[CheckResult] = [
            CheckResult(
                check_id="instruction_length",
                passed=p.min_instruction_chars <= n <= p.max_instruction_chars,
                severity="error",
                message=f"instruction has {n} chars; allowed {p.min_instruction_chars}-"
                f"{p.max_instruction_chars}",
            ),
            CheckResult(
                check_id="acceptance_criteria",
                passed=len(non_empty_criteria) >= p.min_acceptance_criteria,
                severity="error",
                message=f"has {len(non_empty_criteria)} non-empty criteria; "
                f"needs at least {p.min_acceptance_criteria}",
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
            CheckResult(
                check_id="scope_bounded",
                passed=len(spec.target_files) <= p.max_target_files,
                severity="error",
                message=f"declares {len(spec.target_files)} target files (max {p.max_target_files})",
            ),
            CheckResult(
                check_id="internal_consistency",
                passed=bool(spec.title.strip())
                and len(distinct_criteria) == len(non_empty_criteria),
                severity="error",
                message="title is non-empty and acceptance criteria are distinct"
                if (bool(spec.title.strip()) and len(distinct_criteria) == len(non_empty_criteria))
                else "missing title or duplicate acceptance criteria detected",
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

        duplicate_of: str | None = None
        for other in self._existing:
            if other.task_id == spec.task_id or other.repo_id != spec.repo_id:
                continue
            same_title = other.title.strip().lower() == spec.title.strip().lower()
            sim = title_similarity(spec.title, other.title)
            if same_title or sim >= p.duplicate_similarity_threshold:
                duplicate_of = other.task_id
                break
        checks.append(
            CheckResult(
                check_id="uniqueness_no_duplicate",
                passed=duplicate_of is None,
                severity="error",
                message="no duplicate among existing tasks"
                if duplicate_of is None
                else f"duplicates existing task {duplicate_of}",
            )
        )

        missing_structured = [
            name
            for name, val in (
                ("problem_statement", spec.problem_statement),
                ("existing_behavior", spec.existing_behavior),
                ("required_new_behavior", spec.required_new_behavior),
                ("detailed_requirements", spec.detailed_requirements),
                ("edge_cases", spec.edge_cases),
                ("negative_cases", spec.negative_cases),
                ("test_expectations", spec.test_expectations),
                ("feasibility_result", spec.feasibility_result),
            )
            if not val
        ]
        checks.append(
            CheckResult(
                check_id="structured_completeness",
                passed=not missing_structured,
                severity="error" if p.require_structured else "warning",
                message="all structured task specification fields populated"
                if not missing_structured
                else f"missing structured fields: {', '.join(missing_structured)}",
            )
        )

        if self._profile is not None:
            target_syms = [
                s.qualified_name
                for s in self._profile.python_symbols
                if s.file_path in spec.target_files and s.is_public and s.kind in {"class", "function"}
            ]
            checks.append(
                CheckResult(
                    check_id="repository_symbol_grounding",
                    passed=len(target_syms) > 0,
                    severity="warning",
                    message=f"grounded against {len(target_syms)} public symbols in target files"
                    if target_syms
                    else "no public Python symbols indexed in declared target files",
                )
            )

        suggestions = _build_suggestions(checks)
        passed = all(c.passed for c in checks if c.severity == "error")
        return QualityReport(
            task_id=spec.task_id,
            checks=checks,
            passed=passed,
            suggestions=suggestions,
            duplicate_of=duplicate_of,
        )


def _build_suggestions(checks: list[CheckResult]) -> list[str]:
    tips = {
        "instruction_length": "Expand or tighten the task instruction to 200-8000 characters.",
        "acceptance_criteria": "Add at least 3 distinct, observable acceptance criteria.",
        "no_diff_in_instruction": "Remove unified diff / patch markers from the task instruction.",
        "target_files_declared": "Specify at least one existing repository file in target_files.",
        "target_paths_safe": "Replace absolute or parent-traversal paths with safe relative paths.",
        "target_files_exist": "Verify all target_files exist at the pinned baseline commit.",
        "scope_bounded": "Narrow the task to touch at most 8 target files.",
        "internal_consistency": "Ensure a non-empty title and non-duplicate acceptance criteria.",
        "uniqueness_no_duplicate": "Generate a distinct task covering a different module or behavior.",
        "structured_completeness": "Populate problem_statement, edge_cases, negative_cases, and test_expectations.",
        "repository_symbol_grounding": "Target files containing public repository APIs.",
    }
    return [tips[c.check_id] for c in checks if not c.passed and c.check_id in tips]


def _is_safe_relpath(path: str) -> bool:
    p = Path(path)
    return bool(path) and not p.is_absolute() and ".." not in p.parts
