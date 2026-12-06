from kairo.models import ExecutionValidation, TaskSpec
from kairo.quality.report import build_report
from kairo.quality.validator import StaticQualityValidator


def _spec(**over):
    base = dict(
        task_id="click-demo-1234abcd", repo_id="click", base_commit="abc1234",
        title="Demo", instruction="x" * 300,
        acceptance_criteria=["a", "b", "c"], target_files=["src/click/core.py"],
        generated_by="manual",
    )
    base.update(over)
    return TaskSpec(**base)


def test_passes_with_existing_target(tmp_path):
    (tmp_path / "src/click").mkdir(parents=True)
    (tmp_path / "src/click/core.py").write_text("")
    report = StaticQualityValidator(tmp_path).validate(_spec())
    assert report.passed


def test_missing_target_file_fails(tmp_path):
    report = StaticQualityValidator(tmp_path).validate(_spec())
    assert not report.passed
    assert any(c.check_id == "target_files_exist" and not c.passed for c in report.checks)


def test_diff_leak_detected():
    leaked = _spec(instruction="x" * 300 + "\ndiff --git a/f b/f\n")
    report = StaticQualityValidator().validate(leaked)
    assert not report.passed


def test_unsafe_path_rejected():
    report = StaticQualityValidator().validate(_spec(target_files=["../etc/passwd"]))
    assert not report.passed


def test_too_few_criteria_fails():
    assert not StaticQualityValidator().validate(_spec(acceptance_criteria=["a"])).passed


def test_report_never_passes_on_quality_alone():
    quality = StaticQualityValidator().validate(_spec())
    assert quality.passed
    assert build_report("t", quality, None, None).verdict == "incomplete"


def test_report_fails_when_execution_failed():
    quality = StaticQualityValidator().validate(_spec())
    execution = ExecutionValidation(task_id="t", passed=False)
    assert build_report("t", quality, execution, None).verdict == "failed"


def test_duplicate_task_rejected():
    existing = _spec(task_id="click-other-0000", title="Add --json output option to Group")
    candidate = _spec(task_id="click-new-1111", title="Add --json output option to Group")
    report = StaticQualityValidator(existing_tasks=[existing]).validate(candidate)
    assert not report.passed
    assert report.duplicate_of == "click-other-0000"
    assert any(c.check_id == "uniqueness_no_duplicate" and not c.passed for c in report.checks)
    assert report.suggestions


def test_duplicate_acceptance_criteria_fails_consistency():
    bad = _spec(acceptance_criteria=["same", "same", "other"])
    report = StaticQualityValidator().validate(bad)
    assert not report.passed
    assert any(c.check_id == "internal_consistency" and not c.passed for c in report.checks)


def test_too_many_target_files_fails_scope():
    bad = _spec(target_files=[f"src/click/f{i}.py" for i in range(10)])
    report = StaticQualityValidator().validate(bad)
    assert not report.passed
    assert any(c.check_id == "scope_bounded" and not c.passed for c in report.checks)
