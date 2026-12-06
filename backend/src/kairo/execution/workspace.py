"""Disposable git worktrees for validating a task against a base commit."""

from __future__ import annotations

import shutil
from pathlib import Path, PurePosixPath

from kairo.exceptions import ExecutionError
from kairo.execution.runner import CommandRunner
from kairo.models import CommandEvidence


class WorkspaceManager:
    def __init__(self, workspaces_dir: Path, runner: CommandRunner) -> None:
        self._dir = workspaces_dir
        self._runner = runner

    def create(self, repo_path: Path, commit: str, name: str) -> Path:
        self._dir.mkdir(parents=True, exist_ok=True)
        target = self._dir / name
        if target.exists():
            self.remove(repo_path, target)
        ev = self._runner.run(
            ["git", "worktree", "add", "--detach", str(target), commit], cwd=repo_path
        )
        if ev.exit_code != 0:
            raise ExecutionError(f"git worktree add failed: {ev.stderr.strip()[:400]}")
        return target

    def remove(self, repo_path: Path, workspace: Path) -> None:
        self._runner.run(["git", "worktree", "remove", "--force", str(workspace)], cwd=repo_path)
        if workspace.exists():
            shutil.rmtree(workspace, ignore_errors=True)

    def write_files(self, workspace: Path, files: dict[str, str]) -> None:
        root = workspace.resolve()
        for rel, content in files.items():
            p = PurePosixPath(rel)
            if not rel or p.is_absolute() or ".." in p.parts:
                raise ExecutionError(f"Unsafe file path: {rel!r}")
            dest = (root / rel).resolve()
            if root not in dest.parents:
                raise ExecutionError(f"File escapes workspace: {rel!r}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

    def apply_patch(self, workspace: Path, patch: str) -> CommandEvidence:
        check = self._runner.run(
            ["git", "apply", "--check", "-"], cwd=workspace, stdin_text=patch
        )
        if check.exit_code != 0:
            raise ExecutionError(f"Patch does not apply: {check.stderr.strip()[:400]}")
        return self._runner.run(["git", "apply", "-"], cwd=workspace, stdin_text=patch)

    def modified_files(self, workspace: Path) -> list[str]:
        ev = self._runner.run(["git", "diff", "--name-only"], cwd=workspace)
        if ev.exit_code != 0:
            return []
        return [line.strip() for line in ev.stdout.splitlines() if line.strip()]
