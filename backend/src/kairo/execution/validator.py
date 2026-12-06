"""Fail-to-pass, regression, and negative validation on isolated git worktrees.

Uses structured JUnit XML parsing to distinguish assertion failures from discovery,
dependency, environment, or timeout errors. Runs on the host worktree for development;
final untrusted execution must run inside Docker / Harbor (see execution/docker_executor.py).
"""

from __future__ import annotations

import logging
import re
import tempfile
from pathlib import Path

from kairo.evidence.store import FileEvidenceStore
from kairo.exceptions import ExecutionError
from kairo.execution.junit import classify_test_run, is_pytest_command, with_junit_xml
from kairo.execution.runner import CommandRunner
from kairo.execution.workspace import WorkspaceManager
from kairo.models import (
    CommandEvidence,
    ExecutionValidation,
    NegativeValidationResult,
    RepositoryRecord,
    TaskPackage,
)

logger = logging.getLogger(__name__)

_HUNK_HEADER_RE = re.compile(r"^@@ .* @@", re.MULTILINE)


def derive_controlled_fault(patch: str) -> tuple[str, str]:
    """Produce a controlled faulty diff from a multi-hunk patch, or omit patch if single-hunk."""
    parts = re.split(r"(?=^diff --git )", patch, flags=re.MULTILINE)
    file_diffs = [p for p in parts if p.strip()]
    if len(file_diffs) > 1:
        kept = "".join(file_diffs[:-1])
        return kept, "Omitted changes to later file(s) from the reference patch."
    hunks = list(_HUNK_HEADER_RE.finditer(patch))
    if len(hunks) > 1:
        # Keep only the first hunk, omitting subsequent required changes.
        truncated = patch[: hunks[-1].start()].rstrip("\n") + "\n"
        return truncated, "Omitted the final hunk of the reference patch (incomplete implementation)."
    return "", "Omitted reference implementation changes (baseline/unimplemented fault)."


class HostExecutionValidator:
    def __init__(
        self, runner: CommandRunner, workspaces: WorkspaceManager, evidence: FileEvidenceStore
    ) -> None:
        self._runner = runner
        self._ws = workspaces
        self._evidence = evidence

    def validate(self, package: TaskPackage, repo: RepositoryRecord) -> ExecutionValidation:
        if package.tests is None or package.solution is None:
            raise ExecutionError("Package needs both generated tests and a reference solution")
        spec = package.spec
        repo_path = Path(repo.local_path)
        result = ExecutionValidation(task_id=spec.task_id, execution_mode="host_worktree")

        baseline_ws = self._ws.create(repo_path, spec.base_commit, f"{spec.task_id}-baseline")
        solved_ws = self._ws.create(repo_path, spec.base_commit, f"{spec.task_id}-solved")
        faulty_ws = self._ws.create(repo_path, spec.base_commit, f"{spec.task_id}-faulty")
        try:
            with tempfile.TemporaryDirectory(prefix="kairo-junit-") as tmp_dir:
                tmp = Path(tmp_dir)
                for ws in (baseline_ws, solved_ws, faulty_ws):
                    self._ws.write_files(ws, package.tests.files)
                    for cmd in package.setup_commands:
                        setup = self._runner.run(cmd, cwd=ws)
                        self._save(result, "setup", setup)
                        if setup.exit_code != 0:
                            result.notes.append(f"setup failed in {ws.name}: {cmd}")
                            return result

                # 1. Baseline: tests alone must fail with assertion failures (not broken env)
                base_ev, base_summary = self._run_with_junit(
                    package.tests.run_command, baseline_ws, tmp / "baseline.xml"
                )
                result.baseline = base_ev
                result.baseline_parsed = base_summary
                self._save(result, "baseline", base_ev)
                result.baseline_fails = base_summary.classification == "assertion_failure"
                if not result.baseline_fails:
                    result.notes.append(
                        f"baseline did not fail cleanly via assertions: {base_summary.classification}"
                    )

                # 2. Solved: apply reference solution, inspect modified files, run feature & regression
                patch_ev = self._ws.apply_patch(solved_ws, package.solution.patch)
                self._save(result, "apply_patch", patch_ev)
                changed = self._ws.modified_files(solved_ws)
                allowed = set(spec.target_files)
                unexpected = [f for f in changed if allowed and f not in allowed]
                if unexpected:
                    result.notes.append(
                        f"reference solution modified undeclared files: {', '.join(unexpected)}"
                    )

                sol_ev, sol_summary = self._run_with_junit(
                    package.tests.run_command, solved_ws, tmp / "solution.xml"
                )
                result.with_solution = sol_ev
                result.solution_parsed = sol_summary
                self._save(result, "with_solution", sol_ev)
                result.solution_passes = sol_summary.classification == "passed"

                if package.tests.regression_command:
                    reg_ev, reg_summary = self._run_with_junit(
                        package.tests.regression_command, solved_ws, tmp / "regression.xml"
                    )
                    result.regression = reg_ev
                    result.regression_parsed = reg_summary
                    self._save(result, "regression", reg_ev)
                    result.regression_passes = reg_summary.classification == "passed"

                # 3. Negative validation: separate faulty workspace
                if package.fault_patch is not None:
                    fault_patch = package.fault_patch
                    fault_desc = (
                        package.fault_description or "Explicit controlled faulty implementation."
                    )
                else:
                    fault_patch, fault_desc = derive_controlled_fault(package.solution.patch)

                if fault_patch.strip():
                    fault_apply = self._ws.apply_patch(faulty_ws, fault_patch)
                    self._save(result, "apply_fault_patch", fault_apply)

                fault_ev, fault_summary = self._run_with_junit(
                    package.tests.run_command, faulty_ws, tmp / "faulty.xml"
                )
                fault_rec = self._evidence.record_model(
                    result.task_id, "execution", "negative_validation", fault_ev
                )
                result.evidence_ids.append(fault_rec.evidence_id)
                result.negative_validation = NegativeValidationResult(
                    task_id=spec.task_id,
                    fault_description=fault_desc,
                    faulty_patch=fault_patch,
                    tests_executed=fault_summary.total,
                    exit_code=fault_ev.exit_code,
                    outcome_classification=fault_summary.classification,
                    failed_assertions=fault_summary.failure_messages,
                    fault_detected=fault_summary.classification == "assertion_failure"
                    and fault_summary.failed > 0,
                    command_evidence=fault_ev,
                    evidence_id=fault_rec.evidence_id,
                )
        finally:
            self._ws.remove(repo_path, baseline_ws)
            self._ws.remove(repo_path, solved_ws)
            self._ws.remove(repo_path, faulty_ws)

        result.passed = bool(
            result.baseline_fails
            and result.solution_passes
            and (result.regression_passes is not False)
            and (result.negative_validation is not None and result.negative_validation.fault_detected)
        )
        return result

    def _run_with_junit(
        self, command: list[str], cwd: Path, xml_path: Path
    ) -> tuple[CommandEvidence, object]:
        argv = with_junit_xml(command, xml_path)
        ev = self._runner.run(argv, cwd=cwd)
        summary = classify_test_run(ev, xml_path if is_pytest_command(command) else None)
        return ev, summary

    def _save(self, result: ExecutionValidation, kind: str, evidence: CommandEvidence) -> None:
        rec = self._evidence.record_model(result.task_id, "execution", kind, evidence)
        result.evidence_ids.append(rec.evidence_id)
