import json
import subprocess
import sys
from datetime import UTC, datetime

from kairo.evidence.store import FileEvidenceStore
from kairo.execution.junit import classify_test_run, with_junit_xml
from kairo.execution.runner import CommandRunner
from kairo.execution.validator import HostExecutionValidator
from kairo.execution.workspace import WorkspaceManager
from kairo.models import (
    CommandEvidence,
    GeneratedTests,
    ReferenceSolution,
    RepositoryRecord,
    TaskPackage,
    TaskSpec,
)
from kairo.solutions.generator import LLMSolutionGenerator
from kairo.testgen.generator import LLMTestGenerator


def _ev(exit_code: int | None, stdout: str = "", stderr: str = "", timed_out: bool = False):
    return CommandEvidence(
        argv=["pytest"],
        cwd=".",
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        started_at=datetime.now(UTC),
        duration_sec=0.1,
        timed_out=timed_out,
    )


def test_junit_distinguishes_assertion_vs_discovery_vs_dependency(tmp_path):
    fail_xml = tmp_path / "fail.xml"
    fail_xml.write_text(
        '<testsuite tests="2" failures="1" errors="0" skipped="0">'
        '<testcase name="test_ok" classname="t"/>'
        '<testcase name="test_feat" classname="t"><failure message="AssertionError: 1 != 2">trace</failure></testcase>'
        '</testsuite>'
    )
    s_fail = classify_test_run(_ev(1), fail_xml)
    assert s_fail.classification == "assertion_failure"
    assert s_fail.passed == 1 and s_fail.failed == 1
    assert any("test_feat" in m for m in s_fail.failure_messages)

    dep_xml = tmp_path / "dep.xml"
    dep_xml.write_text(
        '<testsuite tests="1" failures="0" errors="1" skipped="0">'
        '<testcase name="collect" classname="t"><error message="ModuleNotFoundError: No module named foo">err</error></testcase>'
        '</testsuite>'
    )
    s_dep = classify_test_run(_ev(2), dep_xml)
    assert s_dep.classification == "dependency_failure"

    s_disc = classify_test_run(_ev(2, stderr="ERROR: file or directory not found"), None)
    assert s_disc.classification == "discovery_failure"

    s_to = classify_test_run(_ev(None, timed_out=True), None)
    assert s_to.classification == "timeout"

    cmd = with_junit_xml([sys.executable, "-m", "pytest", "-q"], tmp_path / "out.xml")
    assert any(a.startswith("--junitxml=") for a in cmd)


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_validator_fail_to_pass_regression_and_negative_validation(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    (repo / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (repo / "test_existing.py").write_text("from calc import add\ndef test_add():\n    assert add(1, 2) == 3\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "init")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()

    spec = TaskSpec(
        task_id="demo-mul-1234abcd",
        repo_id="demo",
        base_commit=sha,
        title="Add mul(a, b) to calc.py",
        instruction="Add mul(a, b) returning product a * b. " * 10,
        acceptance_criteria=["mul(2, 3) == 6", "mul(0, 5) == 0", "add still works"],
        target_files=["calc.py"],
        generated_by="manual",
    )
    solution_patch = (
        "diff --git a/calc.py b/calc.py\n"
        "--- a/calc.py\n"
        "+++ b/calc.py\n"
        "@@ -1,2 +1,5 @@\n"
        " def add(a, b):\n"
        "     return a + b\n"
        "+\n"
        "+def mul(a, b):\n"
        "+    return a * b\n"
    )
    fault_patch = (
        "diff --git a/calc.py b/calc.py\n"
        "--- a/calc.py\n"
        "+++ b/calc.py\n"
        "@@ -1,2 +1,5 @@\n"
        " def add(a, b):\n"
        "     return a + b\n"
        "+\n"
        "+def mul(a, b):\n"
        "+    return a + b  # deliberate bug\n"
    )
    pkg = TaskPackage(
        spec=spec,
        solution=ReferenceSolution(task_id=spec.task_id, patch=solution_patch, generated_by="manual"),
        tests=GeneratedTests(
            task_id=spec.task_id,
            files={
                "test_mul_feature.py": (
                    "import calc\n"
                    "def test_mul_basic():\n"
                    "    assert hasattr(calc, 'mul'), 'mul missing'\n"
                    "    assert calc.mul(2, 3) == 6\n"
                    "def test_mul_zero():\n"
                    "    assert hasattr(calc, 'mul'), 'mul missing'\n"
                    "    assert calc.mul(0, 5) == 0\n"
                )
            },
            run_command=[sys.executable, "-m", "pytest", "-q", "test_mul_feature.py"],
            regression_command=[sys.executable, "-m", "pytest", "-q", "test_existing.py"],
            generated_by="manual",
        ),
        fault_patch=fault_patch,
        fault_description="mul returns a + b instead of a * b",
    )

    store = FileEvidenceStore(tmp_path / "evidence")
    validator = HostExecutionValidator(
        CommandRunner(30),
        WorkspaceManager(tmp_path / "ws", CommandRunner(30)),
        store,
    )
    rec = RepositoryRecord(repo_id="demo", url="https://example.invalid", local_path=str(repo), commit_sha=sha)
    res = validator.validate(pkg, rec)

    assert res.baseline_fails is True
    assert res.baseline_parsed is not None and res.baseline_parsed.classification == "assertion_failure"
    assert res.solution_passes is True
    assert res.solution_parsed is not None and res.solution_parsed.classification == "passed"
    assert res.regression_passes is True
    assert res.negative_validation is not None
    assert res.negative_validation.fault_detected is True
    assert res.negative_validation.outcome_classification == "assertion_failure"
    assert res.passed is True

    records = store.list_for_task(spec.task_id)
    assert len(records) >= 5
    assert all(store.verify(r) for r in records)


def test_solution_and_test_generators_track_files_and_traceability(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    spec = TaskSpec(
        task_id="t1",
        repo_id="demo",
        base_commit="abc1234",
        title="Demo",
        instruction="x" * 250,
        acceptance_criteria=["c1", "c2", "c3"],
        target_files=["a.py"],
        detailed_requirements=["req1"],
        generated_by="fake",
    )

    class _MockLLM:
        model_name = "fake"

        def __init__(self, reply: str) -> None:
            self.reply = reply

        def complete(self, system: str, prompt: str, *, max_tokens: int = 4096) -> str:
            return self.reply

    sol = LLMSolutionGenerator(
        _MockLLM("diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n")
    ).generate(spec, tmp_path)
    assert sol.modified_files == ["a.py"]
    assert sol.unrelated_files == []

    tests = LLMTestGenerator(
        _MockLLM(json.dumps({"files": {"tests/test_a.py": "def test_x(): pass\n"}, "run_command": ["pytest"]}))
    ).generate(spec, tmp_path)
    assert len(tests.traceability) == 1
    assert tests.traceability[0].requirement == "req1"
