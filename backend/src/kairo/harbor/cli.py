"""Harbor 0.25.x CLI wrapper with lint, Docker preflight, and JobResult parsing."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from kairo.exceptions import HarborError
from kairo.execution.runner import CommandRunner
from kairo.harbor import spec
from kairo.models import CommandEvidence, new_id
from kairo.models.validation import HarborValidation


def resolve_harbor_executable(configured: str) -> str:
    """Resolve `harbor` from PATH or the active Python environment's Scripts/bin dir."""
    if configured != "harbor":
        return configured
    found = shutil.which("harbor")
    if found:
        return found
    for candidate_name in ("harbor.exe", "harbor"):
        candidate = Path(sys.executable).resolve().parent / candidate_name
        if candidate.is_file():
            return str(candidate)
    return configured


def parse_harbor_job_result(job_dir: Path) -> tuple[float | None, str | None]:
    """Parse Harbor 0.25.x JobResult JSON from `<job_dir>/result.json`.

    Returns (reward, error_summary).
    """
    result_file = job_dir / "result.json"
    if not result_file.is_file():
        return None, f"Harbor job result missing: {result_file}"
    try:
        data = json.loads(result_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"Invalid Harbor result.json: {exc}"

    trials = data.get("trial_results")
    if isinstance(trials, list) and trials:
        trial = trials[0]
        exc_info = trial.get("exception_info")
        if isinstance(exc_info, dict) and exc_info:
            return None, (
                f"{exc_info.get('exception_type', 'TrialError')}: "
                f"{exc_info.get('exception_message', '')}"
            )
        vr = trial.get("verifier_result")
        if isinstance(vr, dict) and isinstance(vr.get("rewards"), dict):
            rewards = vr["rewards"]
            if "reward" in rewards and isinstance(rewards["reward"], (int, float)):
                return float(rewards["reward"]), None
            for val in rewards.values():
                if isinstance(val, (int, float)):
                    return float(val), None

    # Fallback: read stats.evals if trial_results was excluded
    evals = (data.get("stats") or {}).get("evals") or {}
    for entry in evals.values():
        reward_stats = (entry or {}).get("reward_stats") or {}
        reward_map = reward_stats.get("reward") or {}
        for k, trial_names in reward_map.items():
            if trial_names:
                try:
                    return float(k), None
                except ValueError:
                    pass
    return None, "Harbor result.json did not contain a numeric verifier reward"


class HarborCli:
    def __init__(self, runner: CommandRunner, executable: str, cwd: Path) -> None:
        self._runner = runner
        self._exe = resolve_harbor_executable(executable)
        self._cwd = cwd

    def version(self) -> CommandEvidence:
        return self._runner.run([self._exe, *spec.CLI_VERSION_ARGS], cwd=self._cwd, timeout_sec=60)

    def check_version(self) -> tuple[bool, str]:
        ev = self.version()
        text = (ev.stdout + ev.stderr).strip()
        return (ev.exit_code == 0 and spec.REQUIRED_VERSION_PREFIX in text), text

    def lint(self, task_dir: Path) -> tuple[bool, list[dict], CommandEvidence]:
        ev = self._runner.run(
            [self._exe, *spec.CLI_LINT_ARGS, "--ignore", "shared-verifier", str(task_dir)],
            cwd=self._cwd,
            timeout_sec=60,
        )
        findings: list[dict] = []
        if ev.stdout.strip():
            try:
                parsed = json.loads(ev.stdout)
                if isinstance(parsed, list):
                    findings = parsed
            except json.JSONDecodeError:
                pass
        return (ev.exit_code == 0 and not findings), findings, ev

    def check_docker(self) -> tuple[bool, str]:
        ev = self._runner.run(["docker", "info"], cwd=self._cwd, timeout_sec=15)
        detail = (ev.stderr or ev.stdout).strip()[:400]
        return ev.exit_code == 0, detail

    def run_agent(
        self, task_dir: Path, mode: str, *, jobs_dir: Path | None = None, job_name: str | None = None
    ) -> tuple[CommandEvidence, Path]:
        args = {"oracle": spec.CLI_RUN_ORACLE, "nop": spec.CLI_RUN_NOP}.get(mode)
        if args is None:
            raise HarborError(f"Unsupported agent mode {mode!r}")
        out_jobs = jobs_dir or (self._cwd / "harbor_jobs")
        out_jobs.mkdir(parents=True, exist_ok=True)
        jname = job_name or new_id(f"harbor-{mode}")
        argv = [
            self._exe,
            args[0],
            "--path",
            str(task_dir),
            *args[1:],
            "--jobs-dir",
            str(out_jobs),
            "--job-name",
            jname,
        ]
        ev = self._runner.run(argv, cwd=self._cwd)
        return ev, out_jobs / jname

    def validate(self, task_dir: Path, task_id: str) -> HarborValidation:
        ok, text = self.check_version()
        if not ok:
            raise HarborError(
                f"Harbor {spec.REQUIRED_VERSION_PREFIX}x not available. `--version` said: "
                f"{text[:200] or 'no output'}"
            )
        lint_ok, findings, _ = self.lint(task_dir)
        notes: list[str] = []
        if not lint_ok:
            notes.append(f"harbor lint reported {len(findings)} finding(s)")

        docker_ok, docker_msg = self.check_docker()
        if not docker_ok:
            notes.append(
                f"Docker daemon unavailable; cannot run Harbor oracle/nop agents: {docker_msg}"
            )
            return HarborValidation(
                task_id=task_id,
                spec_status=spec.SPEC_STATUS,
                harbor_version_output=text,
                passed=None,
                notes=notes,
            )

        oracle_ev, oracle_job_dir = self.run_agent(task_dir, "oracle")
        nop_ev, nop_job_dir = self.run_agent(task_dir, "nop")
        oracle_reward, oracle_err = parse_harbor_job_result(oracle_job_dir)
        nop_reward, nop_err = parse_harbor_job_result(nop_job_dir)

        if oracle_err:
            notes.append(f"oracle error: {oracle_err}")
        else:
            notes.append(f"oracle reward: {oracle_reward}")
        if nop_err:
            notes.append(f"nop error: {nop_err}")
        else:
            notes.append(f"nop reward: {nop_reward}")

        if oracle_reward is None or nop_reward is None:
            passed: bool | None = False if (oracle_err or nop_err) else None
        else:
            passed = oracle_reward >= 1.0 and nop_reward == 0.0

        return HarborValidation(
            task_id=task_id,
            spec_status=spec.SPEC_STATUS,
            harbor_version_output=text,
            oracle_run=oracle_ev,
            nop_run=nop_ev,
            passed=passed,
            notes=notes,
        )
