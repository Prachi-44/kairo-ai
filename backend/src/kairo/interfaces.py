"""Module contracts. Implementations depend on these Protocols, not on each other."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, Sequence

from pydantic import BaseModel

from kairo.models import (
    ApprovedRepository,
    CommandEvidence,
    EvidenceRecord,
    ExecutionValidation,
    GeneratedTests,
    Opportunity,
    QualityReport,
    ReferenceSolution,
    RepositoryProfile,
    RepositoryRecord,
    TaskPackage,
    TaskSpec,
)
from kairo.models.validation import HarborValidation


class LLMClient(Protocol):
    def complete(self, system: str, prompt: str, *, max_tokens: int = 4096) -> str: ...

    @property
    def model_name(self) -> str: ...


class RepositoryProvider(Protocol):
    def list_approved(self) -> list[ApprovedRepository]: ...
    def clone(self, repo_id: str, commit: str | None = None) -> RepositoryRecord: ...
    def get_record(self, repo_id: str) -> RepositoryRecord | None: ...


class Analyzer(Protocol):
    def analyze(self, record: RepositoryRecord) -> RepositoryProfile: ...


class OpportunityDiscoverer(Protocol):
    def discover(self, profile: RepositoryProfile, *, limit: int) -> list[Opportunity]: ...


class TaskGenerator(Protocol):
    def generate(self, opportunity: Opportunity, profile: RepositoryProfile) -> TaskSpec: ...


class QualityValidator(Protocol):
    def validate(self, spec: TaskSpec) -> QualityReport: ...


class SolutionGenerator(Protocol):
    def generate(self, spec: TaskSpec, repo_root: Path) -> ReferenceSolution: ...


class TestGenerator(Protocol):
    __test__ = False  # not a pytest class

    def generate(self, spec: TaskSpec, repo_root: Path) -> GeneratedTests: ...


class TaskExecutor(Protocol):
    def validate(self, package: TaskPackage, repo: RepositoryRecord) -> ExecutionValidation: ...


class HarborAdapter(Protocol):
    def package(self, package: TaskPackage, out_dir: Path) -> Path: ...
    def validate(self, task_dir: Path, task_id: str) -> HarborValidation: ...


class EvidenceStore(Protocol):
    def record_model(
        self, task_id: str, stage: str, kind: str, payload: BaseModel
    ) -> EvidenceRecord: ...
    def list_for_task(self, task_id: str) -> Sequence[EvidenceRecord]: ...
    def verify(self, record: EvidenceRecord) -> bool: ...


class CommandRunnerProtocol(Protocol):
    def run(
        self, argv: Sequence[str], cwd: Path, *, timeout_sec: int | None = None
    ) -> CommandEvidence: ...
