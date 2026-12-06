"""Runs stages in order and stops at the first one that cannot complete.

Every stage outcome is recorded truthfully; nothing is skipped silently or simulated.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from kairo.exceptions import (
    ExecutionError,
    HarborError,
    KairoError,
    LLMNotConfiguredError,
    StageNotImplementedError,
)
from kairo.models import (
    ExecutionValidation,
    Opportunity,
    PipelineRun,
    PipelineStage,
    QualityReport,
    RepositoryProfile,
    RepositoryRecord,
    StageResult,
    StageStatus,
    TaskPackage,
    TaskSpec,
    new_id,
    utcnow,
)
from kairo.quality.report import build_report
from kairo.quality.validator import StaticQualityValidator
from kairo.services import Services
from kairo.solutions.generator import LLMSolutionGenerator
from kairo.tasks.generator import LLMOpportunityDiscoverer, LLMTaskGenerator
from kairo.testgen.generator import LLMTestGenerator

logger = logging.getLogger(__name__)

STAGE_ORDER = list(PipelineStage)


@dataclass
class _Ctx:
    repo_id: str
    record: RepositoryRecord | None = None
    profile: RepositoryProfile | None = None
    opportunities: list[Opportunity] = field(default_factory=list)
    spec: TaskSpec | None = None
    quality: QualityReport | None = None
    package: TaskPackage | None = None
    harbor_dir: Path | None = None


class PipelineOrchestrator:
    def __init__(self, services: Services, *, max_tasks: int = 1) -> None:
        self._s = services
        self._max_tasks = max_tasks

    def run(self, repo_id: str) -> PipelineRun:
        run = PipelineRun(run_id=new_id("run"), repo_id=repo_id)
        ctx = _Ctx(repo_id=repo_id)
        steps: dict[PipelineStage, Callable[[_Ctx, PipelineRun], str]] = {
            PipelineStage.REPOSITORY: self._repository,
            PipelineStage.ANALYSIS: self._analysis,
            PipelineStage.DISCOVERY: self._discovery,
            PipelineStage.TASK_GENERATION: self._task_generation,
            PipelineStage.QUALITY: self._quality,
            PipelineStage.SOLUTION: self._solution,
            PipelineStage.TESTS: self._tests,
            PipelineStage.ENVIRONMENT: self._environment,
            PipelineStage.EXECUTION: self._execution,
            PipelineStage.HARBOR_PACKAGING: self._harbor_packaging,
            PipelineStage.HARBOR_VALIDATION: self._harbor_validation,
        }
        stopped = False
        for stage in STAGE_ORDER:
            if stopped or stage not in steps:
                status = StageStatus.NOT_RUN
                run.results.append(
                    StageResult(
                        stage=stage,
                        status=status,
                        finished_at=utcnow(),
                        message="not reached" if stopped else "no orchestrator step yet",
                    )
                )
                continue
            result = StageResult(stage=stage, status=StageStatus.COMPLETED)
            try:
                result.message = steps[stage](ctx, run)
            except LLMNotConfiguredError as exc:
                result.status, result.message = StageStatus.BLOCKED, exc.message
            except StageNotImplementedError as exc:
                result.status, result.message = StageStatus.NOT_IMPLEMENTED, exc.message
            except KairoError as exc:
                if "Docker daemon is not running" in exc.message:
                    result.status = StageStatus.BLOCKED
                else:
                    result.status = StageStatus.FAILED
                result.message = exc.message
                logger.warning("Stage %s %s: %s", stage, result.status, exc.message)
            result.finished_at = utcnow()
            run.results.append(result)
            if result.status is not StageStatus.COMPLETED:
                stopped = True
        self._s.store.save("runs", run.run_id, run)
        return run

    # ---- steps -------------------------------------------------------------
    def _repository(self, ctx: _Ctx, run: PipelineRun) -> str:
        ctx.record = self._s.repos.clone(ctx.repo_id)
        self._s.store.save("repositories", ctx.repo_id, ctx.record)
        return f"checked out {ctx.record.commit_sha[:12]}"

    def _analysis(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.record is not None
        ctx.profile = self._s.analyzer.analyze(ctx.record)
        self._s.store.save("profiles", ctx.repo_id, ctx.profile)
        return f"{len(ctx.profile.python_symbols)} python symbols indexed"

    def _discovery(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.profile is not None and ctx.record is not None
        existing_titles = [
            t.title for t in self._s.store.list("tasks", TaskSpec) if t.repo_id == ctx.repo_id
        ]
        discoverer = LLMOpportunityDiscoverer(
            self._s.llm,
            repo_root=Path(ctx.record.local_path),
            existing_titles=existing_titles,
        )
        ctx.opportunities = discoverer.discover(ctx.profile, limit=self._max_tasks + 2)
        if not ctx.opportunities:
            raise KairoError("LLM returned no usable opportunities")
        return f"{len(ctx.opportunities)} opportunities"

    def _task_generation(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.profile is not None and ctx.record is not None
        ctx.spec = LLMTaskGenerator(
            self._s.llm, repo_root=Path(ctx.record.local_path)
        ).generate(ctx.opportunities[0], ctx.profile)
        self._s.store.save("tasks", ctx.spec.task_id, ctx.spec)
        run.task_ids.append(ctx.spec.task_id)
        return f"task {ctx.spec.task_id}"

    def _quality(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.spec is not None and ctx.record is not None
        existing_tasks = self._s.store.list("tasks", TaskSpec)
        report = StaticQualityValidator(
            Path(ctx.record.local_path),
            existing_tasks=existing_tasks,
            profile=ctx.profile,
        ).validate(ctx.spec)
        ctx.quality = report
        self._s.store.save("quality", ctx.spec.task_id, report)
        if not report.passed:
            failed = [c.check_id for c in report.checks if not c.passed and c.severity == "error"]
            raise KairoError(f"quality checks failed: {', '.join(failed)}")
        return "quality checks passed"

    def _solution(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.spec is not None and ctx.record is not None
        solution = LLMSolutionGenerator(self._s.llm).generate(
            ctx.spec, Path(ctx.record.local_path)
        )
        ctx.package = TaskPackage(spec=ctx.spec, solution=solution)
        return f"reference patch drafted ({len(solution.modified_files)} file(s))"

    def _tests(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.spec is not None and ctx.record is not None and ctx.package is not None
        ctx.package.tests = LLMTestGenerator(self._s.llm).generate(
            ctx.spec, Path(ctx.record.local_path)
        )
        self._s.store.save("packages", ctx.spec.task_id, ctx.package)
        return f"{len(ctx.package.tests.files)} test file(s) drafted"

    def _environment(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.spec is not None and ctx.package is not None
        approved = self._s.repos.get_approved(ctx.repo_id)
        env_spec = self._s.env_gen.generate(ctx.spec, approved)
        ctx.package.environment_dockerfile = env_spec.dockerfile
        ctx.package.workdir = env_spec.workdir
        self._s.store.save("packages", ctx.spec.task_id, ctx.package)
        return f"generated Dockerfile (workdir {env_spec.workdir})"

    def _execution(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.package is not None and ctx.record is not None
        ev = self._s.docker_executor.validate(ctx.package, ctx.record)
        self._s.store.save("execution", ctx.package.spec.task_id, ev)
        if not ev.passed:
            raise ExecutionError(
                f"container validation failed (baseline_fails={ev.baseline_fails}, "
                f"solution_passes={ev.solution_passes})"
            )
        return "container fail-to-pass, regression, and negative validation passed"

    def _harbor_packaging(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.package is not None
        ctx.harbor_dir = self._s.harbor_writer.package(
            ctx.package, self._s.settings.harbor_tasks_dir
        )
        lint_ok, findings, _ = self._s.harbor_cli.lint(ctx.harbor_dir)
        if not lint_ok:
            raise HarborError(f"harbor lint reported {len(findings)} finding(s)")
        return f"packaged & linted {ctx.harbor_dir.name}"

    def _harbor_validation(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.harbor_dir is not None and ctx.spec is not None
        hv = self._s.harbor_cli.validate(ctx.harbor_dir, ctx.spec.task_id)
        self._s.store.save("harbor", ctx.spec.task_id, hv)
        ev = self._s.store.load("execution", ctx.spec.task_id, ExecutionValidation)
        report = build_report(ctx.spec.task_id, ctx.quality, ev, hv)
        self._s.store.save("reports", ctx.spec.task_id, report)
        if hv.passed is not True:
            raise HarborError("; ".join(hv.notes) or "Harbor validation did not pass")
        return "Harbor oracle passed and nop failed"
