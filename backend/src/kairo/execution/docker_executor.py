"""Docker-isolated TaskExecutor with strict container restrictions.

Never falls back to host execution if Docker is unavailable.
Restrictions applied to every task container:
- --network=none (no outbound network)
- --user kairo (non-root UID 1000)
- --cap-drop=ALL & --security-opt=no-new-privileges:true
- --cpus=2, --memory=2g, --pids-limit=256
- No Docker socket mount, no KAIRO_* secrets in container env
"""

from __future__ import annotations

import shlex
import shutil
import tempfile
from pathlib import Path

from kairo.environment.generator import EnvironmentGenerator
from kairo.evidence.store import FileEvidenceStore
from kairo.exceptions import ExecutionError
from kairo.execution.junit import classify_test_run, is_pytest_command, with_junit_xml
from kairo.execution.runner import CommandRunner
from kairo.execution.validator import derive_controlled_fault
from kairo.models import (
    CommandEvidence,
    ExecutionValidation,
    NegativeValidationResult,
    RepositoryRecord,
    TaskPackage,
    new_id,
)


class DockerTaskExecutor:
    def __init__(
        self,
        runner: CommandRunner,
        evidence: FileEvidenceStore,
        env_gen: EnvironmentGenerator | None = None,
    ) -> None:
        self._runner = runner
        self._evidence = evidence
        self._env_gen = env_gen or EnvironmentGenerator()

    def check_available(self) -> tuple[bool, str]:
        ev = self._runner.run(["docker", "info"], cwd=Path("."), timeout_sec=15)
        detail = (ev.stderr or ev.stdout).strip()[:400]
        return ev.exit_code == 0, detail

    def validate(self, package: TaskPackage, repo: RepositoryRecord) -> ExecutionValidation:
        if package.tests is None or package.solution is None:
            raise ExecutionError("Package needs both generated tests and a reference solution")
        ok, detail = self.check_available()
        if not ok:
            raise ExecutionError(
                "Docker daemon is not running; cannot execute generated code safely "
                f"outside an isolated container ({detail or 'docker info failed'})."
            )

        spec = package.spec
        result = ExecutionValidation(task_id=spec.task_id, execution_mode="docker_sandbox")
        image_tag = f"kairo-{spec.task_id.lower()}-{new_id('img').split('-', 1)[1]}"[:120]

        with tempfile.TemporaryDirectory(prefix="kairo-docker-") as tmp_dir:
            tmp = Path(tmp_dir)
            ctx_dir = tmp / "context"
            ctx_dir.mkdir()
            checkout_dst = ctx_dir / "repo"

            # Export clean baseline snapshot at spec.base_commit using git worktree
            export_ev = self._runner.run(
                ["git", "clone", "--no-hardlinks", repo.local_path, str(checkout_dst)],
                cwd=tmp,
            )
            if export_ev.exit_code != 0:
                raise ExecutionError(f"Failed to stage repo context: {export_ev.stderr[:300]}")
            co_ev = self._runner.run(
                ["git", "checkout", "--detach", spec.base_commit], cwd=checkout_dst
            )
            if co_ev.exit_code != 0:
                raise ExecutionError(f"Failed to checkout {spec.base_commit}: {co_ev.stderr[:300]}")

            dockerfile = self._env_gen.generate_local_context_dockerfile(repo.repo_id)
            (ctx_dir / "Dockerfile").write_text(dockerfile, encoding="utf-8", newline="\n")

            build_ev = self._runner.run(
                ["docker", "build", "-t", image_tag, "."], cwd=ctx_dir
            )
            self._save(result, "docker_build", build_ev)
            if build_ev.exit_code != 0:
                result.notes.append(f"docker build failed: {build_ev.stderr[:400]}")
                return result

            tests_dir = tmp / "tests_mount"
            tests_dir.mkdir()
            for rel, content in package.tests.files.items():
                dest = tests_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8", newline="\n")

            out_dir = tmp / "out"
            out_dir.mkdir()

            try:
                base_ev, base_summary = self._run_in_container(
                    image_tag,
                    tests_dir,
                    out_dir,
                    "baseline.xml",
                    package.tests.run_command,
                    patch_text=None,
                )
                result.baseline = base_ev
                result.baseline_parsed = base_summary
                self._save(result, "baseline", base_ev)
                result.baseline_fails = base_summary.classification == "assertion_failure"

                sol_ev, sol_summary = self._run_in_container(
                    image_tag,
                    tests_dir,
                    out_dir,
                    "solution.xml",
                    package.tests.run_command,
                    patch_text=package.solution.patch,
                )
                result.with_solution = sol_ev
                result.solution_parsed = sol_summary
                self._save(result, "with_solution", sol_ev)
                result.solution_passes = sol_summary.classification == "passed"

                if package.tests.regression_command:
                    reg_ev, reg_summary = self._run_in_container(
                        image_tag,
                        tests_dir,
                        out_dir,
                        "regression.xml",
                        package.tests.regression_command,
                        patch_text=package.solution.patch,
                    )
                    result.regression = reg_ev
                    result.regression_parsed = reg_summary
                    self._save(result, "regression", reg_ev)
                    result.regression_passes = reg_summary.classification == "passed"

                if package.fault_patch is not None:
                    fault_patch = package.fault_patch
                    fault_desc = package.fault_description or "Controlled faulty implementation."
                else:
                    fault_patch, fault_desc = derive_controlled_fault(package.solution.patch)

                fault_ev, fault_summary = self._run_in_container(
                    image_tag,
                    tests_dir,
                    out_dir,
                    "faulty.xml",
                    package.tests.run_command,
                    patch_text=fault_patch or None,
                )
                rec = self._evidence.record_model(
                    result.task_id, "execution", "negative_validation", fault_ev
                )
                result.evidence_ids.append(rec.evidence_id)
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
                    evidence_id=rec.evidence_id,
                )
            finally:
                self._runner.run(["docker", "rmi", "-f", image_tag], cwd=tmp, timeout_sec=30)
                shutil.rmtree(checkout_dst, ignore_errors=True)

        result.passed = bool(
            result.baseline_fails
            and result.solution_passes
            and (result.regression_passes is not False)
            and (result.negative_validation is not None and result.negative_validation.fault_detected)
        )
        return result

    def _run_in_container(
        self,
        image_tag: str,
        tests_dir: Path,
        out_dir: Path,
        xml_name: str,
        command: list[str],
        *,
        patch_text: str | None,
    ) -> tuple[CommandEvidence, object]:
        container_xml = Path("/kairo-out") / xml_name
        host_xml = out_dir / xml_name
        host_xml.unlink(missing_ok=True)
        inner_cmd = with_junit_xml(command, container_xml)
        script = "set -u\ncp -r /kairo-tests/. /app/\n"
        if patch_text:
            script += "git apply - <<'KAIRO_EOF'\n" + patch_text.rstrip("\n") + "\nKAIRO_EOF\n"
        script += shlex.join(inner_cmd) + "\n"

        argv = [
            "docker", "run", "--rm",
            "--network=none",
            "--user", "kairo",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--cpus=2",
            "--memory=2g",
            "--pids-limit=256",
            "-v", f"{tests_dir}:/kairo-tests:ro",
            "-v", f"{out_dir}:/kairo-out:rw",
            image_tag,
            "bash", "-c", script,
        ]
        ev = self._runner.run(argv, cwd=out_dir)
        summary = classify_test_run(ev, host_xml if is_pytest_command(command) else None)
        return ev, summary

    def _save(self, result: ExecutionValidation, kind: str, evidence: CommandEvidence) -> None:
        rec = self._evidence.record_model(result.task_id, "execution", kind, evidence)
        result.evidence_ids.append(rec.evidence_id)
