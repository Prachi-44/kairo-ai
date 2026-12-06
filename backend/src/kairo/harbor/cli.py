"""Thin wrapper over the `harbor` executable. Captures raw evidence; does not parse output.

Result parsing is NOT implemented because the output format of `harbor run` has not been
verified for v0.25.x.
"""

from __future__ import annotations

from pathlib import Path

from kairo.exceptions import HarborError
from kairo.execution.runner import CommandRunner
from kairo.harbor import spec
from kairo.models import CommandEvidence
from kairo.models.validation import HarborValidation


class HarborCli:
    def __init__(self, runner: CommandRunner, executable: str, cwd: Path) -> None:
        self._runner = runner
        self._exe = executable
        self._cwd = cwd

    def version(self) -> CommandEvidence:
        return self._runner.run([self._exe, *spec.CLI_VERSION_ARGS], cwd=self._cwd, timeout_sec=60)

    def check_version(self) -> tuple[bool, str]:
        ev = self.version()
        text = (ev.stdout + ev.stderr).strip()
        return (ev.exit_code == 0 and spec.REQUIRED_VERSION_PREFIX in text), text

    def run_agent(self, task_dir: Path, mode: str) -> CommandEvidence:
        args = {"oracle": spec.CLI_RUN_ORACLE, "nop": spec.CLI_RUN_NOP}.get(mode)
        if args is None:
            raise HarborError(f"Unsupported agent mode {mode!r}")
        return self._runner.run(
            [self._exe, args[0], "--path", str(task_dir), *args[1:]], cwd=self._cwd
        )

    def validate(self, task_dir: Path, task_id: str) -> HarborValidation:
        ok, text = self.check_version()
        if not ok:
            raise HarborError(
                f"Harbor {spec.REQUIRED_VERSION_PREFIX}x not available. `--version` said: "
                f"{text[:200] or 'no output'}"
            )
        return HarborValidation(
            task_id=task_id,
            spec_status=spec.SPEC_STATUS,
            harbor_version_output=text,
            oracle_run=self.run_agent(task_dir, "oracle"),
            nop_run=self.run_agent(task_dir, "nop"),
            passed=None,
            notes=[
                "Harbor result parsing is not implemented; verdict left undecided.",
                "Expected once parsed: oracle run succeeds, nop run does not.",
            ],
        )
