"""Runs stages in order and stops at the first one that cannot complete.

Today the chain can complete REPOSITORY and ANALYSIS without extra setup. With an LLM
adapter it can continue through TESTS. It stops at ENVIRONMENT, which is not implemented.
Every stage outcome is recorded truthfully; nothing is skipped silently or simulated.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field

from kairo.exceptions import (
    KairoError,
    LLMNotConfiguredError,
    StageNotImplementedError,
)
from kairo.models import (
    Opportunity,
    PipelineRun,
    PipelineStage,
    RepositoryProfile,
    RepositoryRecord,
    StageResult,
    StageStatus,
    TaskPackage,
    TaskSpec,
    new_id,
    utcnow,
)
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
    package: TaskPackage | None = None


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
        }
        stopped = False
        for stage in STAGE_ORDER:
            if stopped or stage not in steps:
                status = StageStatus.NOT_RUN
                run.results.append(StageResult(stage=stage, status=status,
                                               finished_at=utcnow(),
                                               message="not reached" if stopped else
                                               "no orchestrator step yet"))
                continue
            result = StageResult(stage=stage, status=StageStatus.COMPLETED)
            try:
                result.message = steps[stage](ctx, run)
            except LLMNotConfiguredError as exc:
                result.status, result.message = StageStatus.BLOCKED, exc.message
            except StageNotImplementedError as exc:
                result.status, result.message = StageStatus.NOT_IMPLEMENTED, exc.message
            except KairoError as exc:
                result.status, result.message = StageStatus.FAILED, exc.message
                logger.warning("Stage %s failed: %s", stage, exc.message)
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
        from pathlib import Path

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
        from pathlib import Path

        ctx.spec = LLMTaskGenerator(
            self._s.llm, repo_root=Path(ctx.record.local_path)
        ).generate(ctx.opportunities[0], ctx.profile)
        self._s.store.save("tasks", ctx.spec.task_id, ctx.spec)
        run.task_ids.append(ctx.spec.task_id)
        return f"task {ctx.spec.task_id}"

    def _quality(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.spec is not None and ctx.record is not None
        from pathlib import Path

        existing_tasks = self._s.store.list("tasks", TaskSpec)
        report = StaticQualityValidator(
            Path(ctx.record.local_path),
            existing_tasks=existing_tasks,
            profile=ctx.profile,
        ).validate(ctx.spec)
        self._s.store.save("quality", ctx.spec.task_id, report)
        if not report.passed:
            failed = [c.check_id for c in report.checks if not c.passed and c.severity == "error"]
            raise KairoError(f"quality checks failed: {', '.join(failed)}")
        return "static checks passed"

    def _solution(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.spec is not None and ctx.record is not None
        from pathlib import Path

        solution = LLMSolutionGenerator(self._s.llm).generate(
            ctx.spec, Path(ctx.record.local_path)
        )
        ctx.package = TaskPackage(spec=ctx.spec, solution=solution)
        return "reference patch drafted (not yet applied or verified)"

    def _tests(self, ctx: _Ctx, run: PipelineRun) -> str:
        assert ctx.spec is not None and ctx.record is not None and ctx.package is not None
        from pathlib import Path

        ctx.package.tests = LLMTestGenerator(self._s.llm).generate(
            ctx.spec, Path(ctx.record.local_path)
        )
        self._s.store.save("packages", ctx.spec.task_id, ctx.package)
        return "tests drafted (not yet run)"

    def _environment(self, ctx: _Ctx, run: PipelineRun) -> str:
        raise StageNotImplementedError(
            "Environment generation is not implemented; execution and Harbor stages "
            "cannot run without it."
        )
