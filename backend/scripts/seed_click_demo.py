"""Seed a repository-grounded reference task for pallets/click (verified against checkout).

Does not execute generated code on the host and does not fabricate execution or Harbor
results. Checks patch applicability via `git apply --check` in a temporary worktree,
runs StaticQualityValidator, and packages + lints the Harbor 0.25.0 task directory.
"""

from __future__ import annotations

import difflib
import shutil
import subprocess
import tempfile
from pathlib import Path

from kairo.config import Settings
from kairo.models import (
    GeneratedTests,
    Opportunity,
    ReferenceSolution,
    TaskDecision,
    TaskPackage,
    TaskSpec,
    TestTraceabilityEntry,
)
from kairo.quality.report import build_report
from kairo.quality.validator import StaticQualityValidator
from kairo.services import build_services

_OLD_BLOCK = '''    name = "integer range"

    def _clamp(self, bound: int, dir: t.Literal[1, -1], open: bool) -> int:
        if not open:
            return bound

        return bound + dir'''

_NEW_SOLUTION_BLOCK = '''    name = "integer range"
    step: int | None

    def __init__(
        self,
        min: int | None = None,
        max: int | None = None,
        min_open: bool = False,
        max_open: bool = False,
        clamp: bool = False,
        step: int | None = None,
    ) -> None:
        if step is not None and (isinstance(step, bool) or not isinstance(step, int) or step <= 0):
            raise ValueError("step must be a positive integer.")
        super().__init__(
            min=min, max=max, min_open=min_open, max_open=max_open, clamp=clamp
        )
        self.step = step

    def to_info_dict(self) -> NumberRangeInfoDict[int]:
        info = super().to_info_dict()
        if self.step is not None:
            info["step"] = self.step  # type: ignore[typeddict-unknown-key]
        return info

    def convert(
        self,
        value: t.SupportsInt | t.SupportsIndex,
        param: Parameter | None,
        ctx: Context | None,
    ) -> int:
        rv = super().convert(value, param, ctx)
        if self.step is not None:
            origin = (self.min + 1 if self.min_open else self.min) if self.min is not None else 0
            if (rv - origin) % self.step != 0:
                if self.clamp:
                    offset = (rv - origin) // self.step
                    candidate = origin + offset * self.step
                    if self.min is not None and candidate < origin:
                        candidate = origin
                    if self.max is not None:
                        upper = self.max - 1 if self.max_open else self.max
                        if candidate > upper:
                            candidate -= self.step
                    return candidate
                self.fail(
                    _("{value} is not aligned to step {step} from {origin}.").format(
                        value=rv, step=self.step, origin=origin
                    ),
                    param,
                    ctx,
                )
        return rv

    def _clamp(self, bound: int, dir: t.Literal[1, -1], open: bool) -> int:
        target = bound if not open else bound + dir
        if self.step is None:
            return target
        origin = (self.min + 1 if self.min_open else self.min) if self.min is not None else 0
        if dir == -1:
            return origin + ((target - origin) // self.step) * self.step
        rem = (target - origin) % self.step
        return target if rem == 0 else target + (self.step - rem)

    def __repr__(self) -> str:
        step_part = f" step={self.step}" if self.step is not None else ""
        clamp = " clamped" if self.clamp else ""
        return f"<{type(self).__name__} {self._describe_range()}{step_part}{clamp}>"'''

_NEW_FAULT_BLOCK = '''    name = "integer range"
    step: int | None

    def __init__(
        self,
        min: int | None = None,
        max: int | None = None,
        min_open: bool = False,
        max_open: bool = False,
        clamp: bool = False,
        step: int | None = None,
    ) -> None:
        super().__init__(
            min=min, max=max, min_open=min_open, max_open=max_open, clamp=clamp
        )
        # Deliberate fault: accepts step without validating <= 0 or enforcing alignment
        self.step = step

    def _clamp(self, bound: int, dir: t.Literal[1, -1], open: bool) -> int:
        if not open:
            return bound

        return bound + dir'''


def _make_git_diff(src_text: str, rel_path: str, old_block: str, new_block: str) -> str:
    if old_block not in src_text:
        raise RuntimeError(f"Expected target block not found in {rel_path}")
    updated = src_text.replace(old_block, new_block, 1)
    diff_lines = list(
        difflib.unified_diff(
            src_text.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
        )
    )
    return f"diff --git a/{rel_path} b/{rel_path}\n" + "".join(diff_lines)

TEST_FILE_CONTENT = '''import pytest

import click
from click.testing import CliRunner


def test_int_range_step_valid_values():
    param_type = click.IntRange(0, 10, step=2)
    assert param_type.convert("0", None, None) == 0
    assert param_type.convert("4", None, None) == 4
    assert param_type.convert("10", None, None) == 10


def test_int_range_step_open_min_origin():
    param_type = click.IntRange(0, 10, min_open=True, step=3)
    assert param_type.convert("1", None, None) == 1
    assert param_type.convert("4", None, None) == 4
    with pytest.raises(click.BadParameter):
        param_type.convert("3", None, None)


def test_int_range_step_rejects_misaligned_and_invalid_step():
    with pytest.raises(ValueError):
        click.IntRange(0, 10, step=0)
    with pytest.raises(ValueError):
        click.IntRange(0, 10, step=-2)
    with pytest.raises(ValueError):
        click.IntRange(0, 10, step=True)

    param_type = click.IntRange(0, 10, step=5)
    with pytest.raises(click.BadParameter):
        param_type.convert("3", None, None)


def test_int_range_step_clamp_and_cli_integration():
    param_type = click.IntRange(0, 10, clamp=True, step=4)
    assert param_type.convert("-3", None, None) == 0
    assert param_type.convert("15", None, None) == 8

    @click.command()
    @click.option("--count", type=click.IntRange(2, 12, step=2))
    def cmd(count):
        click.echo(str(count))

    runner = CliRunner()
    ok = runner.invoke(cmd, ["--count", "6"])
    assert ok.exit_code == 0 and ok.output.strip() == "6"
    bad = runner.invoke(cmd, ["--count", "5"])
    assert bad.exit_code != 0
'''


def seed_click_demo(settings: Settings | None = None) -> dict[str, object]:
    settings = settings or Settings.from_env()
    sv = build_services(settings)
    rec = sv.repos.get_record("click")
    if rec is None:
        raise RuntimeError("Click repository must be cloned before seeding demo task.")
    prof = sv.analyzer.analyze(rec)
    sv.store.save("profiles", "click", prof)

    opp = Opportunity(
        opportunity_id="opp-click-intrange-step",
        repo_id="click",
        title="Add step validation support to click.IntRange",
        rationale=(
            "IntRange supports min, max, min_open, max_open, and clamp, but lacks a step "
            "increment constraint common in CLI numeric parameters."
        ),
        category="api_extension",
        target_files=["src/click/types.py"],
        source="manual",
        extension_point="src/click/types.py:IntRange (subclass of _NumberRangeBase)",
        existing_behavior_evidence=(
            "IntRange inherits _NumberRangeBase.__init__(min, max, min_open, max_open, clamp) "
            "and validates only lower/upper bounds."
        ),
        supporting_references=[
            "src/click/types.py:603 _NumberRangeBase",
            "src/click/types.py:715 IntRange",
        ],
        related_tests=["tests/test_types/test_IntRange.py", "tests/test_info_dict.py"],
        feasibility_notes="Self-contained extension on IntRange preserving to_info_dict() when step is None.",
    )
    sv.store.save("opportunities", opp.opportunity_id, opp)

    task_id = "click-intrange-step-08b803cf"
    spec = TaskSpec(
        task_id=task_id,
        repo_id="click",
        base_commit=rec.commit_sha,
        opportunity_id=opp.opportunity_id,
        title="Add step parameter validation to click.IntRange",
        instruction=(
            "Extend click.IntRange in src/click/types.py to accept an optional `step: int | None = None` "
            "keyword/positional parameter after `clamp`. Validate that `step` (when provided) is a strictly "
            "positive integer (not a bool); raise ValueError otherwise. During conversion, enforce that the "
            "converted integer is aligned to `step` starting from `min + 1` (if `min_open`) or `min` (if `min` "
            "is set), or from `0` when `min` is None. When `clamp=True`, clamp out-of-range or unaligned values "
            "to the nearest valid stepped integer within bounds. Preserve existing `to_info_dict()` output when "
            "`step is None` so existing serialization tests continue to pass."
        ),
        acceptance_criteria=[
            "IntRange(..., step=k) accepts integers aligned with step from effective lower origin.",
            "Unaligned integers raise click.BadParameter when clamp=False.",
            "Non-positive or boolean step values raise ValueError on construction.",
            "clamp=True clamps out-of-bounds and unaligned values to valid stepped values within bounds.",
            "to_info_dict() remains unchanged when step is None and includes 'step' when set.",
        ],
        target_files=["src/click/types.py"],
        generated_by="manual",
        problem_statement=(
            "CLI options using click.IntRange cannot enforce discrete increments such as multiples of 2 or 5 "
            "without custom callback boilerplate."
        ),
        existing_behavior=(
            "IntRange accepts min, max, min_open, max_open, and clamp; any integer inside the bounds passes."
        ),
        required_new_behavior=(
            "IntRange accepts step: int | None = None, rejects invalid steps at init, enforces step alignment "
            "in convert(), and adjusts _clamp() for stepped bounds."
        ),
        detailed_requirements=[
            "Add step: int | None = None to IntRange.__init__.",
            "Raise ValueError if step is bool, non-int, or <= 0.",
            "Check (rv - origin) % step == 0 in IntRange.convert().",
            "Support stepped clamping in _clamp() and convert() when clamp=True.",
        ],
        technical_constraints=[
            "Do not alter existing IntRange.to_info_dict() keys when step is None.",
            "Preserve full backward compatibility with tests/test_types/test_IntRange.py and tests/test_info_dict.py.",
        ],
        edge_cases=[
            "min_open=True shifts step origin to min + 1.",
            "min=None uses origin 0.",
            "Upper clamp must not exceed max (or max - 1 when max_open=True).",
        ],
        negative_cases=[
            "step=0, step=-1, and step=True raise ValueError.",
            "Misaligned value with clamp=False raises click.BadParameter.",
        ],
        test_expectations=[
            "Pytest suite verifies valid stepped values, open bounds, invalid step construction, clamping, and CLI invocation.",
        ],
        complexity="medium",
        feasibility_result="Verified directly against src/click/types.py and tests/test_info_dict.py.",
    )
    sv.store.save("tasks", task_id, spec)

    quality = StaticQualityValidator(
        Path(rec.local_path), existing_tasks=[spec], profile=prof
    ).validate(spec)
    sv.store.save("quality", task_id, quality)

    types_text = (Path(rec.local_path) / "src/click/types.py").read_text(encoding="utf-8")
    solution_patch = _make_git_diff(types_text, "src/click/types.py", _OLD_BLOCK, _NEW_SOLUTION_BLOCK)
    fault_patch = _make_git_diff(types_text, "src/click/types.py", _OLD_BLOCK, _NEW_FAULT_BLOCK)

    solution = ReferenceSolution(
        task_id=task_id,
        patch=solution_patch,
        generated_by="manual",
        summary="Adds step parameter validation, stepped clamping, and info-dict serialization to click.IntRange.",
        modified_files=["src/click/types.py"],
        unrelated_files=[],
    )
    tests = GeneratedTests(
        task_id=task_id,
        files={"tests/test_intrange_step_kairo.py": TEST_FILE_CONTENT},
        run_command=["pytest", "-p", "no:cacheprovider", "-q", "tests/test_intrange_step_kairo.py"],
        regression_command=["pytest", "-p", "no:cacheprovider", "-q", "tests/test_types/test_IntRange.py", "tests/test_info_dict.py"],
        traceability=[
            TestTraceabilityEntry(
                requirement="Enforce step alignment on valid values",
                acceptance_criterion=spec.acceptance_criteria[0],
                test_names=["test_int_range_step_valid_values", "test_int_range_step_open_min_origin"],
                category="feature",
            ),
            TestTraceabilityEntry(
                requirement="Reject invalid step and misaligned input",
                acceptance_criterion=spec.acceptance_criteria[2],
                test_names=["test_int_range_step_rejects_misaligned_and_invalid_step"],
                category="negative",
            ),
            TestTraceabilityEntry(
                requirement="Clamping and CLI integration",
                acceptance_criterion=spec.acceptance_criteria[3],
                test_names=["test_int_range_step_clamp_and_cli_integration"],
                category="edge_case",
            ),
        ],
        generated_by="manual",
    )
    env_spec = sv.env_gen.generate(spec, sv.repos.get_approved("click"))
    pkg = TaskPackage(
        spec=spec,
        solution=solution,
        tests=tests,
        fault_patch=fault_patch,
        fault_description="Accepts step without validating <= 0 or checking alignment in convert().",
        environment_dockerfile=env_spec.dockerfile,
        workdir=env_spec.workdir,
    )
    sv.store.save("packages", task_id, pkg)
    sv.store.save("decisions", task_id, TaskDecision(task_id=task_id, decision="accepted", notes="Verified against Click source."))

    # Check both patches apply cleanly in an isolated temporary git worktree (no code execution)
    with tempfile.TemporaryDirectory(prefix="kairo-patch-check-") as tmp:
        ws = Path(tmp) / "ws"
        subprocess.run(
            ["git", "worktree", "add", "--detach", str(ws), rec.commit_sha],
            cwd=rec.local_path, check=True, capture_output=True,
        )
        try:
            sol_chk = subprocess.run(
                ["git", "apply", "--check", "-"], cwd=ws, input=solution_patch, text=True, capture_output=True
            )
            flt_chk = subprocess.run(
                ["git", "apply", "--check", "-"], cwd=ws, input=fault_patch, text=True, capture_output=True
            )
            if sol_chk.returncode != 0:
                raise RuntimeError(f"Solution patch check failed: {sol_chk.stderr}")
            if flt_chk.returncode != 0:
                raise RuntimeError(f"Fault patch check failed: {flt_chk.stderr}")
        finally:
            subprocess.run(
                ["git", "worktree", "remove", "--force", str(ws)],
                cwd=rec.local_path, capture_output=True,
            )
            shutil.rmtree(ws, ignore_errors=True)

    harbor_dir = sv.harbor_writer.package(pkg, settings.harbor_tasks_dir)
    lint_ok, findings, _ = sv.harbor_cli.lint(harbor_dir)
    report = build_report(task_id, quality, None, None)
    sv.store.save("reports", task_id, report)

    return {
        "task_id": task_id,
        "quality_passed": quality.passed,
        "harbor_dir": str(harbor_dir),
        "harbor_lint_ok": lint_ok,
        "harbor_findings": findings,
        "verdict": report.verdict,
    }


if __name__ == "__main__":
    print(seed_click_demo())
