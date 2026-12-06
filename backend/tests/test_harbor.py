import tomllib

import pytest

from kairo.exceptions import HarborError
from kairo.harbor import spec
from kairo.harbor.adapter import HarborTaskWriter, render_solve_script, render_task_toml
from kairo.models import GeneratedTests, ReferenceSolution, TaskPackage, TaskSpec


def _package(**over):
    s = TaskSpec(task_id="click-demo-1234abcd", repo_id="click", base_commit="abc1234",
                 title="Demo", instruction="Do the thing.", acceptance_criteria=["a", "b", "c"],
                 target_files=["src/click/core.py"], generated_by="manual")
    base = dict(
        spec=s,
        solution=ReferenceSolution(task_id=s.task_id, patch="diff --git a/x b/x\n+1\n",
                                   generated_by="manual"),
        tests=GeneratedTests(task_id=s.task_id, files={"tests/test_demo.py": "def test(): pass\n"},
                             run_command=["pytest", "-q", "tests/test_demo.py"],
                             generated_by="manual"),
        environment_dockerfile="FROM python:3.12-slim\nWORKDIR /app\n",
        workdir="/app",
    )
    base.update(over)
    return TaskPackage(**base)


def test_spec_is_marked_provisional():
    assert spec.SPEC_STATUS == "provisional"
    assert spec.REQUIRED_VERSION_PREFIX == "0.25."


def test_task_toml_is_valid_and_minimal():
    data = tomllib.loads(render_task_toml("click-demo-1234abcd"))
    assert data == {"schema_version": "1.4", "task": {"name": "kairo/click-demo-1234abcd"}}


def test_task_toml_rejects_bad_name_and_bad_extra():
    with pytest.raises(HarborError):
        render_task_toml("Bad Name")
    with pytest.raises(HarborError):
        render_task_toml("ok-name", extra_toml="not = [valid")


def test_writer_creates_expected_layout(tmp_path):
    task_dir = HarborTaskWriter().package(_package(), tmp_path)
    for rel in (spec.TASK_TOML, spec.INSTRUCTION_MD, spec.ENVIRONMENT_DOCKERFILE,
                spec.TESTS_ENTRYPOINT, spec.SOLUTION_ENTRYPOINT,
                "tests/files/tests/test_demo.py"):
        assert (task_dir / rel).is_file(), rel
    verifier = (task_dir / spec.TESTS_ENTRYPOINT).read_text()
    assert spec.VERIFIER_REWARD_PATH in verifier and "pytest -q tests/test_demo.py" in verifier


def test_writer_refuses_without_dockerfile(tmp_path):
    with pytest.raises(HarborError):
        HarborTaskWriter().package(_package(environment_dockerfile=None), tmp_path)


def test_solve_script_rejects_terminator_collision():
    bad = _package(solution=ReferenceSolution(task_id="t", patch="a\nKAIRO_PATCH_EOF\nb\n",
                                              generated_by="manual"))
    with pytest.raises(HarborError):
        render_solve_script(bad)
