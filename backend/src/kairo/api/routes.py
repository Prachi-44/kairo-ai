from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from kairo import __version__
from kairo.exceptions import KairoError, NotFoundError
from kairo.harbor import spec as harbor_spec
from kairo.llm.client import NotConfiguredLLMClient, setup_guide
from kairo.models import (
    ApprovedRepository,
    EvidenceRecord,
    ExecutionValidation,
    HarborValidation,
    Opportunity,
    PipelineRun,
    QualityReport,
    RepositoryProfile,
    RepositoryRecord,
    StageInfo,
    TaskDecision,
    TaskPackage,
    TaskSpec,
    ValidationReport,
)
from kairo.pipeline.orchestrator import PipelineOrchestrator
from kairo.pipeline.registry import STAGE_REGISTRY
from kairo.quality.report import build_report, render_markdown_report
from kairo.quality.validator import StaticQualityValidator
from kairo.services import Services
from kairo.tasks.generator import LLMOpportunityDiscoverer, LLMTaskGenerator

router = APIRouter()


def _s(request: Request) -> Services:
    return request.app.state.services


class CloneRequest(BaseModel):
    commit: str | None = None


class RunRequest(BaseModel):
    repo_id: str = "click"
    max_tasks: int = Field(default=1, ge=1, le=5)


class DiscoverRequest(BaseModel):
    limit: int = Field(default=5, ge=1, le=10)


class GenerateTaskRequest(BaseModel):
    repo_id: str = "click"
    opportunity_id: str | None = None


class DecisionRequest(BaseModel):
    decision: Literal["accepted", "rejected"]
    notes: str = ""


class HarborStatus(BaseModel):
    spec_status: str
    required_version_prefix: str
    cli_available: bool
    cli_output: str
    docker_available: bool = False
    docker_output: str = ""


class LLMStatus(BaseModel):
    configured: bool
    provider: str | None = None
    model: str | None = None
    message: str


class EvidenceEntry(BaseModel):
    record: EvidenceRecord
    verified: bool


class HarborPackageResult(BaseModel):
    task_id: str
    task_dir: str
    lint_ok: bool
    findings: list[dict] = Field(default_factory=list)


class TaskDetail(BaseModel):
    spec: TaskSpec
    quality: QualityReport | None = None
    package: TaskPackage | None = None
    execution: ExecutionValidation | None = None
    harbor: HarborValidation | None = None
    report: ValidationReport | None = None
    decision: TaskDecision | None = None
    harbor_dir: str | None = None
    evidence: list[EvidenceEntry] = Field(default_factory=list)


@router.get("/health")
def health(request: Request) -> dict[str, str]:
    return {"status": "ok", "version": __version__, "env": _s(request).settings.env}


@router.get("/llm/status", response_model=LLMStatus)
def llm_status(request: Request):
    s = _s(request)
    if isinstance(s.llm, NotConfiguredLLMClient):
        return LLMStatus(
            configured=False,
            provider=s.settings.llm_provider,
            model=s.settings.llm_model,
            message=setup_guide(),
        )
    return LLMStatus(
        configured=True,
        provider=s.settings.llm_provider,
        model=s.settings.llm_model,
        message=f"Configured ({s.llm.model_name})",
    )


@router.get("/repositories/approved", response_model=list[ApprovedRepository])
def approved(request: Request):
    return _s(request).repos.list_approved()


@router.post("/repositories/{repo_id}/clone", response_model=RepositoryRecord)
def clone(repo_id: str, body: CloneRequest, request: Request):
    s = _s(request)
    record = s.repos.clone(repo_id, body.commit)
    s.store.save("repositories", repo_id, record)
    return record


@router.get("/repositories/{repo_id}", response_model=RepositoryRecord)
def repository(repo_id: str, request: Request):
    record = _s(request).repos.get_record(repo_id)
    if record is None:
        raise NotFoundError(f"{repo_id} has not been cloned")
    return record


@router.post("/repositories/{repo_id}/analyze", response_model=RepositoryProfile)
def analyze(repo_id: str, request: Request):
    s = _s(request)
    record = s.repos.get_record(repo_id)
    if record is None:
        raise NotFoundError(f"{repo_id} has not been cloned")
    profile = s.analyzer.analyze(record)
    s.store.save("profiles", repo_id, profile)
    return profile


@router.get("/repositories/{repo_id}/profile", response_model=RepositoryProfile)
def profile(repo_id: str, request: Request):
    s = _s(request)
    s.repos.get_approved(repo_id)
    found = s.store.load("profiles", repo_id, RepositoryProfile)
    if found is None:
        raise NotFoundError(f"No analysis stored for {repo_id}")
    return found


@router.post("/repositories/{repo_id}/discover", response_model=list[Opportunity])
def discover_opportunities(repo_id: str, body: DiscoverRequest, request: Request):
    s = _s(request)
    record = s.repos.get_record(repo_id)
    if record is None:
        raise NotFoundError(f"{repo_id} has not been cloned")
    prof = s.store.load("profiles", repo_id, RepositoryProfile)
    if prof is None:
        prof = s.analyzer.analyze(record)
        s.store.save("profiles", repo_id, prof)
    existing_titles = [t.title for t in s.store.list("tasks", TaskSpec) if t.repo_id == repo_id]
    opps = LLMOpportunityDiscoverer(
        s.llm, repo_root=Path(record.local_path), existing_titles=existing_titles
    ).discover(prof, limit=body.limit)
    for opp in opps:
        s.store.save("opportunities", opp.opportunity_id, opp)
    return opps


@router.get("/repositories/{repo_id}/opportunities", response_model=list[Opportunity])
def list_opportunities(repo_id: str, request: Request):
    s = _s(request)
    s.repos.get_approved(repo_id)
    return [o for o in s.store.list("opportunities", Opportunity) if o.repo_id == repo_id]


@router.get("/pipeline/stages", response_model=list[StageInfo])
def stages():
    return STAGE_REGISTRY


@router.post("/pipeline/runs", response_model=PipelineRun)
def start_run(body: RunRequest, request: Request):
    s = _s(request)
    s.repos.get_approved(body.repo_id)
    return PipelineOrchestrator(s, max_tasks=body.max_tasks).run(body.repo_id)


@router.get("/pipeline/runs", response_model=list[PipelineRun])
def runs(request: Request):
    return list(reversed(_s(request).store.list("runs", PipelineRun)))


@router.post("/tasks/generate", response_model=TaskDetail)
def generate_task(body: GenerateTaskRequest, request: Request):
    s = _s(request)
    record = s.repos.get_record(body.repo_id)
    if record is None:
        raise NotFoundError(f"{body.repo_id} has not been cloned")
    prof = s.store.load("profiles", body.repo_id, RepositoryProfile)
    if prof is None:
        prof = s.analyzer.analyze(record)
        s.store.save("profiles", body.repo_id, prof)

    opp: Opportunity | None = None
    if body.opportunity_id:
        opp = s.store.load("opportunities", body.opportunity_id, Opportunity)
        if opp is None:
            raise NotFoundError(f"Unknown opportunity {body.opportunity_id}")
    else:
        existing_titles = [
            t.title for t in s.store.list("tasks", TaskSpec) if t.repo_id == body.repo_id
        ]
        opps = LLMOpportunityDiscoverer(
            s.llm, repo_root=Path(record.local_path), existing_titles=existing_titles
        ).discover(prof, limit=3)
        if not opps:
            raise KairoError("LLM returned no usable opportunities")
        for item in opps:
            s.store.save("opportunities", item.opportunity_id, item)
        opp = opps[0]

    spec = LLMTaskGenerator(s.llm, repo_root=Path(record.local_path)).generate(opp, prof)
    existing_tasks = s.store.list("tasks", TaskSpec)
    quality = StaticQualityValidator(
        Path(record.local_path), existing_tasks=existing_tasks, profile=prof
    ).validate(spec)
    s.store.save("tasks", spec.task_id, spec)
    s.store.save("quality", spec.task_id, quality)
    return _assemble_task_detail(s, spec)


@router.get("/tasks", response_model=list[TaskSpec])
def tasks(request: Request):
    return _s(request).store.list("tasks", TaskSpec)


@router.get("/tasks/{task_id}", response_model=TaskDetail)
def task(task_id: str, request: Request):
    s = _s(request)
    spec = s.store.load("tasks", task_id, TaskSpec)
    if spec is None:
        raise NotFoundError(f"Unknown task {task_id}")
    return _assemble_task_detail(s, spec)


@router.post("/tasks/{task_id}/decision", response_model=TaskDecision)
def decide_task(task_id: str, body: DecisionRequest, request: Request):
    s = _s(request)
    spec = s.store.load("tasks", task_id, TaskSpec)
    if spec is None:
        raise NotFoundError(f"Unknown task {task_id}")
    decision = TaskDecision(task_id=task_id, decision=body.decision, notes=body.notes)
    s.store.save("decisions", task_id, decision)
    return decision


@router.post("/tasks/{task_id}/quality", response_model=QualityReport)
def rerun_quality(task_id: str, request: Request):
    s = _s(request)
    spec = s.store.load("tasks", task_id, TaskSpec)
    if spec is None:
        raise NotFoundError(f"Unknown task {task_id}")
    rec = s.repos.get_record(spec.repo_id)
    prof = s.store.load("profiles", spec.repo_id, RepositoryProfile)
    existing = s.store.list("tasks", TaskSpec)
    report = StaticQualityValidator(
        Path(rec.local_path) if rec else None,
        existing_tasks=existing,
        profile=prof,
    ).validate(spec)
    s.store.save("quality", task_id, report)
    return report


@router.post("/tasks/{task_id}/package-harbor", response_model=HarborPackageResult)
def package_harbor(task_id: str, request: Request):
    s = _s(request)
    spec = s.store.load("tasks", task_id, TaskSpec)
    if spec is None:
        raise NotFoundError(f"Unknown task {task_id}")
    pkg = s.store.load("packages", task_id, TaskPackage)
    if pkg is None or pkg.solution is None or pkg.tests is None:
        raise KairoError("Task needs a reference solution and generated tests before Harbor packaging")
    if pkg.environment_dockerfile is None or pkg.workdir is None:
        approved_repo = s.repos.get_approved(spec.repo_id)
        env_spec = s.env_gen.generate(spec, approved_repo)
        pkg.environment_dockerfile = env_spec.dockerfile
        pkg.workdir = env_spec.workdir
        s.store.save("packages", task_id, pkg)
    task_dir = s.harbor_writer.package(pkg, s.settings.harbor_tasks_dir)
    lint_ok, findings, _ = s.harbor_cli.lint(task_dir)
    return HarborPackageResult(
        task_id=task_id,
        task_dir=str(task_dir),
        lint_ok=lint_ok,
        findings=findings,
    )


@router.post("/tasks/{task_id}/validate", response_model=ValidationReport)
def validate_task(task_id: str, request: Request):
    s = _s(request)
    spec = s.store.load("tasks", task_id, TaskSpec)
    if spec is None:
        raise NotFoundError(f"Unknown task {task_id}")
    rec = s.repos.get_record(spec.repo_id)
    if rec is None:
        raise NotFoundError(f"{spec.repo_id} has not been cloned")
    pkg = s.store.load("packages", task_id, TaskPackage)
    if pkg is None or pkg.solution is None or pkg.tests is None:
        raise KairoError("Task needs a reference solution and generated tests before validation")
    quality = s.store.load("quality", task_id, QualityReport)
    if quality is None:
        quality = StaticQualityValidator(Path(rec.local_path)).validate(spec)
        s.store.save("quality", task_id, quality)

    if pkg.environment_dockerfile is None or pkg.workdir is None:
        env_spec = s.env_gen.generate(spec, s.repos.get_approved(spec.repo_id))
        pkg.environment_dockerfile = env_spec.dockerfile
        pkg.workdir = env_spec.workdir
        s.store.save("packages", task_id, pkg)

    ev = s.docker_executor.validate(pkg, rec)
    s.store.save("execution", task_id, ev)
    task_dir = s.harbor_writer.package(pkg, s.settings.harbor_tasks_dir)
    hv = s.harbor_cli.validate(task_dir, task_id)
    s.store.save("harbor", task_id, hv)
    report = build_report(task_id, quality, ev, hv)
    s.store.save("reports", task_id, report)
    return report


@router.get("/tasks/{task_id}/evidence", response_model=list[EvidenceEntry])
def task_evidence(task_id: str, request: Request):
    s = _s(request)
    records = s.evidence.list_for_task(task_id)
    return [EvidenceEntry(record=r, verified=s.evidence.verify(r)) for r in records]


@router.get("/tasks/{task_id}/evidence/{evidence_id}")
def task_evidence_payload(task_id: str, evidence_id: str, request: Request):
    s = _s(request)
    records = s.evidence.list_for_task(task_id)
    for rec in records:
        if rec.evidence_id == evidence_id:
            return {"record": rec.model_dump(mode="json"), "payload": s.evidence.load_payload(rec)}
    raise NotFoundError(f"Unknown evidence {evidence_id} for task {task_id}")


@router.get("/tasks/{task_id}/report/export")
def export_report(
    task_id: str,
    request: Request,
    fmt: Literal["json", "markdown"] = Query(default="json", alias="format"),
):
    s = _s(request)
    spec = s.store.load("tasks", task_id, TaskSpec)
    if spec is None:
        raise NotFoundError(f"Unknown task {task_id}")
    detail = _assemble_task_detail(s, spec)
    report = detail.report or build_report(task_id, detail.quality, detail.execution, detail.harbor)
    if fmt == "markdown":
        md = render_markdown_report(
            spec,
            report,
            package=detail.package,
            records=[e.record for e in detail.evidence],
        )
        return PlainTextResponse(
            md,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{task_id}-evidence.md"'},
        )
    bundle = {
        "spec": spec.model_dump(mode="json"),
        "report": report.model_dump(mode="json"),
        "package": detail.package.model_dump(mode="json") if detail.package else None,
        "decision": detail.decision.model_dump(mode="json") if detail.decision else None,
        "evidence": [e.model_dump(mode="json") for e in detail.evidence],
    }
    return JSONResponse(
        bundle,
        headers={"Content-Disposition": f'attachment; filename="{task_id}-evidence.json"'},
    )


@router.get("/evidence/reports", response_model=list[ValidationReport])
def list_reports(request: Request):
    s = _s(request)
    out: list[ValidationReport] = []
    for spec in s.store.list("tasks", TaskSpec):
        stored = s.store.load("reports", spec.task_id, ValidationReport)
        if stored is not None:
            out.append(stored)
            continue
        q = s.store.load("quality", spec.task_id, QualityReport)
        ex = s.store.load("execution", spec.task_id, ExecutionValidation)
        hb = s.store.load("harbor", spec.task_id, HarborValidation)
        out.append(build_report(spec.task_id, q, ex, hb))
    return out


@router.get("/harbor/status", response_model=HarborStatus)
def harbor_status(request: Request):
    s = _s(request)
    ok, text = s.harbor_cli.check_version()
    docker_ok, docker_msg = s.harbor_cli.check_docker()
    return HarborStatus(
        spec_status=harbor_spec.SPEC_STATUS,
        required_version_prefix=harbor_spec.REQUIRED_VERSION_PREFIX,
        cli_available=ok,
        cli_output=text[:300],
        docker_available=docker_ok,
        docker_output=docker_msg[:300],
    )


def _assemble_task_detail(s: Services, spec: TaskSpec) -> TaskDetail:
    tid = spec.task_id
    quality = s.store.load("quality", tid, QualityReport)
    package = s.store.load("packages", tid, TaskPackage)
    execution = s.store.load("execution", tid, ExecutionValidation)
    harbor = s.store.load("harbor", tid, HarborValidation)
    report = s.store.load("reports", tid, ValidationReport) or build_report(
        tid, quality, execution, harbor
    )
    decision = s.store.load("decisions", tid, TaskDecision)
    harbor_path = s.settings.harbor_tasks_dir / tid
    records = s.evidence.list_for_task(tid)
    return TaskDetail(
        spec=spec,
        quality=quality,
        package=package,
        execution=execution,
        harbor=harbor,
        report=report,
        decision=decision,
        harbor_dir=str(harbor_path) if harbor_path.is_dir() else None,
        evidence=[EvidenceEntry(record=r, verified=s.evidence.verify(r)) for r in records],
    )
