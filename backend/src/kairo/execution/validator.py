"""Fail-to-pass validation on the host.

SCAFFOLDED: the logic is real but has not been run against a live repository. Known limits:
- A non-zero baseline exit code is treated as 'tests fail'. It cannot distinguish an
  assertion failure from a broken environment. Parse structured test output (for example
  JUnit XML) to close this gap.
- Dependency installation is whatever `TaskPackage.setup_commands` says; no defaults exist.
- Runs on the host, not in a sandbox. Final validation must happen through Harbor.
"""

from __future__ import annotations

import logging
from pathlib import Path

from kairo.evidence.store import FileEvidenceStore
from kairo.exceptions import ExecutionError
from kairo.execution.runner import CommandRunner
from kairo.execution.workspace import WorkspaceManager
from kairo.models import ExecutionValidation, RepositoryRecord, TaskPackage

logger = logging.getLogger(__name__)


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
        result = ExecutionValidation(task_id=spec.task_id)

        baseline_ws = self._ws.create(repo_path, spec.base_commit, f"{spec.task_id}-baseline")
        solved_ws = self._ws.create(repo_path, spec.base_commit, f"{spec.task_id}-solved")
        try:
            for ws in (baseline_ws, solved_ws):
                self._ws.write_files(ws, package.tests.files)
                for cmd in package.setup_commands:
                    setup = self._runner.run(cmd, cwd=ws)
                    self._save(result, "setup", setup)
                    if setup.exit_code != 0:
                        result.notes.append(f"setup failed in {ws.name}: {cmd}")
                        return result
            result.baseline = self._runner.run(package.tests.run_command, cwd=baseline_ws)
            self._save(result, "baseline", result.baseline)

            patch_ev = self._ws.apply_patch(solved_ws, package.solution.patch)
            self._save(result, "apply_patch", patch_ev)
            result.with_solution = self._runner.run(package.tests.run_command, cwd=solved_ws)
            self._save(result, "with_solution", result.with_solution)
        finally:
            self._ws.remove(repo_path, baseline_ws)
            self._ws.remove(repo_path, solved_ws)

        b, s = result.baseline, result.with_solution
        result.baseline_fails = (b.exit_code not in (0, None)) and not b.timed_out
        result.solution_passes = s.exit_code == 0
        result.passed = bool(result.baseline_fails and result.solution_passes)
        if result.baseline_fails:
            result.notes.append(
                "baseline failure is inferred from a non-zero exit code only"
            )
        return result

    def _save(self, result: ExecutionValidation, kind: str, evidence) -> None:
        rec = self._evidence.record_model(result.task_id, "execution", kind, evidence)
        result.evidence_ids.append(rec.evidence_id)
