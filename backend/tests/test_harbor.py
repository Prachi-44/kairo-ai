import json
import tomllib

import pytest

from kairo.environment.generator import EnvironmentGenerator
from kairo.evidence.store import FileEvidenceStore
from kairo.exceptions import ExecutionError, HarborError
from kairo.execution.docker_executor import DockerTaskExecutor
from kairo.execution.runner import CommandRunner
from kairo.harbor import spec
from kairo.harbor.adapter import HarborTaskWriter, render_solve_script, render_task_toml
from kairo.harbor.cli import HarborCli, parse_harbor_job_result
from kairo.models import (
    ApprovedRepository,
    GeneratedTests,
    ReferenceSolution,
    RepositoryRecord,
    TaskPackage,
    TaskSpec,
)


def _package(**over):
    s = TaskSpec(
        task_id="click-demo-1234abcd",
        repo_id="click",
        base_commit="abc1234",
        title="Demo task",
        instruction="Do the thing cleanly and safely.",
        acceptance_criteria=["a", "b", "c"],
        target_files=["src/click/core.py"],
        generated_by="manual",
    )
    base = {
        "spec": s,
        "solution": ReferenceSolution(
            task_id=s.task_id, patch="diff --git a/x b/x\n+1\n", generated_by="manual"
        ),
        "tests": GeneratedTests(
            task_id=s.task_id,
            files={"tests/test_demo.py": "def test(): pass\n"},
            run_command=["pytest", "-q", "tests/test_demo.py"],
            generated_by="manual",
        ),
        "environment_dockerfile": "FROM python:3.12-slim\nRUN useradd -m -u 1000 kairo\nWORKDIR /app\nUSER kairo\n",
        "workdir": "/app",
    }
    base.update(over)
    return TaskPackage(**base)


def test_spec_is_marked_provisional_until_docker_oracle_passes():
    assert spec.SPEC_STATUS == "provisional"
    assert spec.REQUIRED_VERSION_PREFIX == "0.25."


def test_task_toml_validates_against_harbor_0_25_schema():
    raw = render_task_toml("click-demo-1234abcd", description="Demo task", workdir="/app")
    data = tomllib.loads(raw)
    assert data["schema_version"] == "1.4"
    assert data["task"]["name"] == "kairo/click-demo-1234abcd"
    assert data["verifier"]["environment_mode"] == "shared"
    assert data["agent"]["user"] == "kairo"
    assert data["environment"]["network_mode"] == "no-network"


def test_task_toml_rejects_bad_name_and_bad_extra():
    with pytest.raises(HarborError):
        render_task_toml("Bad Name")
    with pytest.raises(HarborError):
        render_task_toml("ok-name", extra_toml="not = [valid")


def test_writer_creates_expected_layout_and_passes_harbor_lint(tmp_path):
    task_dir = HarborTaskWriter().package(_package(), tmp_path)
    for rel in (
        spec.TASK_TOML,
        spec.INSTRUCTION_MD,
        spec.ENVIRONMENT_DOCKERFILE,
        spec.TESTS_ENTRYPOINT,
        spec.SOLUTION_ENTRYPOINT,
        "tests/files/tests/test_demo.py",
    ):
        assert (task_dir / rel).is_file(), rel
    verifier = (task_dir / spec.TESTS_ENTRYPOINT).read_text()
    assert spec.VERIFIER_REWARD_PATH in verifier and "pytest -q tests/test_demo.py" in verifier
    # Scripts must use LF endings for Linux containers
    assert "\r\n" not in (task_dir / spec.TESTS_ENTRYPOINT).read_bytes().decode("utf-8")

    cli = HarborCli(CommandRunner(30), "harbor", tmp_path)
    ok, _ = cli.check_version()
    if ok:
        lint_ok, findings, _ = cli.lint(task_dir)
        assert lint_ok, findings


def test_writer_refuses_without_dockerfile(tmp_path):
    with pytest.raises(HarborError):
        HarborTaskWriter().package(_package(environment_dockerfile=None), tmp_path)


def test_solve_script_rejects_terminator_collision():
    bad = _package(
        solution=ReferenceSolution(
            task_id="t", patch="a\nKAIRO_PATCH_EOF\nb\n", generated_by="manual"
        )
    )
    with pytest.raises(HarborError):
        render_solve_script(bad)


def test_parse_harbor_job_result(tmp_path):
    job_dir = tmp_path / "job1"
    job_dir.mkdir()
    (job_dir / "result.json").write_text(
        json.dumps({
            "trial_results": [
                {"trial_name": "t1", "verifier_result": {"rewards": {"reward": 1.0}}, "exception_info": None}
            ]
        })
    )
    reward, err = parse_harbor_job_result(job_dir)
    assert reward == 1.0 and err is None

    err_dir = tmp_path / "job_err"
    err_dir.mkdir()
    (err_dir / "result.json").write_text(
        json.dumps({
            "trial_results": [
                {
                    "trial_name": "t1",
                    "verifier_result": None,
                    "exception_info": {"exception_type": "DockerError", "exception_message": "daemon down"},
                }
            ]
        })
    )
    reward2, err2 = parse_harbor_job_result(err_dir)
    assert reward2 is None and "DockerError" in (err2 or "")


def test_environment_generator_and_docker_executor_block_without_daemon(tmp_path, monkeypatch):
    pkg = _package()
    env_spec = EnvironmentGenerator().generate(
        pkg.spec,
        ApprovedRepository(
            repo_id="click", name="pallets/click", url="https://github.com/pallets/click",
            primary_language="python", is_initial_target=True,
        ),
    )
    assert "USER kairo" in env_spec.dockerfile
    assert pkg.spec.base_commit in env_spec.dockerfile

    exe = DockerTaskExecutor(CommandRunner(15), FileEvidenceStore(tmp_path / "ev"))
    monkeypatch.setattr(exe, "check_available", lambda: (False, "daemon stopped"))
    repo = RepositoryRecord(
        repo_id="click", url="https://github.com/pallets/click",
        local_path=str(tmp_path), commit_sha="abc1234",
    )
    with pytest.raises(ExecutionError, match="Docker daemon is not running"):
        exe.validate(pkg, repo)
