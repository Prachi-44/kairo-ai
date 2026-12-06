from datetime import datetime
from typing import Literal

from pydantic import Field

from kairo.models.common import KairoModel, utcnow


class TaskDraft(KairoModel):
    """Shape the LLM must return for task generation."""

    title: str
    instruction: str
    acceptance_criteria: list[str]
    target_files: list[str]
    problem_statement: str = ""
    existing_behavior: str = ""
    required_new_behavior: str = ""
    detailed_requirements: list[str] = Field(default_factory=list)
    technical_constraints: list[str] = Field(default_factory=list)
    edge_cases: list[str] = Field(default_factory=list)
    negative_cases: list[str] = Field(default_factory=list)
    test_expectations: list[str] = Field(default_factory=list)
    complexity: Literal["low", "medium", "high"] | None = None
    feasibility_result: str = ""


class TaskSpec(KairoModel):
    task_id: str
    repo_id: str
    base_commit: str
    opportunity_id: str | None = None
    title: str
    instruction: str  # what the solving agent sees; must not leak the solution
    acceptance_criteria: list[str]
    target_files: list[str]  # existing files expected to change
    generated_by: str  # model identifier or "manual"
    created_at: datetime = Field(default_factory=utcnow)
    problem_statement: str = ""
    existing_behavior: str = ""
    required_new_behavior: str = ""
    detailed_requirements: list[str] = Field(default_factory=list)
    technical_constraints: list[str] = Field(default_factory=list)
    edge_cases: list[str] = Field(default_factory=list)
    negative_cases: list[str] = Field(default_factory=list)
    test_expectations: list[str] = Field(default_factory=list)
    complexity: Literal["low", "medium", "high"] | None = None
    feasibility_result: str = ""


class ReferenceSolution(KairoModel):
    task_id: str
    patch: str  # unified diff against base_commit
    generated_by: str
    created_at: datetime = Field(default_factory=utcnow)


class GeneratedTests(KairoModel):
    task_id: str
    files: dict[str, str]  # relative path -> content
    run_command: list[str]  # argv, no shell
    generated_by: str
    created_at: datetime = Field(default_factory=utcnow)


class TaskPackage(KairoModel):
    spec: TaskSpec
    solution: ReferenceSolution | None = None
    tests: GeneratedTests | None = None
    environment_dockerfile: str | None = None  # environment module is not implemented
    workdir: str | None = None  # absolute path inside the task environment
    setup_commands: list[list[str]] = Field(default_factory=list)  # run before tests, host side
