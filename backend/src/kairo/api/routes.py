from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

from kairo import __version__
from kairo.exceptions import NotFoundError
from kairo.harbor import spec as harbor_spec
from kairo.models import (
    ApprovedRepository,
    PipelineRun,
    QualityReport,
    RepositoryProfile,
    RepositoryRecord,
    StageInfo,
    TaskSpec,
)
from kairo.pipeline.orchestrator import PipelineOrchestrator
from kairo.pipeline.registry import STAGE_REGISTRY
from kairo.services import Services

router = APIRouter()


def _s(request: Request) -> Services:
    return request.app.state.services


class CloneRequest(BaseModel):
    commit: str | None = None


class RunRequest(BaseModel):
    repo_id: str = "click"


class HarborStatus(BaseModel):
    spec_status: str
    required_version_prefix: str
    cli_available: bool
    cli_output: str


class TaskDetail(BaseModel):
    spec: TaskSpec
    quality: QualityReport | None = None


@router.get("/health")
def health(request: Request) -> dict[str, str]:
    return {"status": "ok", "version": __version__, "env": _s(request).settings.env}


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


@router.get("/pipeline/stages", response_model=list[StageInfo])
def stages():
    return STAGE_REGISTRY


@router.post("/pipeline/runs", response_model=PipelineRun)
def start_run(body: RunRequest, request: Request):
    s = _s(request)
    s.repos.get_approved(body.repo_id)
    return PipelineOrchestrator(s).run(body.repo_id)


@router.get("/pipeline/runs", response_model=list[PipelineRun])
def runs(request: Request):
    return list(reversed(_s(request).store.list("runs", PipelineRun)))


@router.get("/tasks", response_model=list[TaskSpec])
def tasks(request: Request):
    return _s(request).store.list("tasks", TaskSpec)


@router.get("/tasks/{task_id}", response_model=TaskDetail)
def task(task_id: str, request: Request):
    s = _s(request)
    spec = s.store.load("tasks", task_id, TaskSpec)
    if spec is None:
        raise NotFoundError(f"Unknown task {task_id}")
    return TaskDetail(spec=spec, quality=s.store.load("quality", task_id, QualityReport))


@router.get("/harbor/status", response_model=HarborStatus)
def harbor_status(request: Request):
    ok, text = _s(request).harbor_cli.check_version()
    return HarborStatus(
        spec_status=harbor_spec.SPEC_STATUS,
        required_version_prefix=harbor_spec.REQUIRED_VERSION_PREFIX,
        cli_available=ok,
        cli_output=text[:300],
    )
