"""LLM-backed independent test generation with traceability."""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from pydantic import BaseModel, Field

from kairo.exceptions import LLMResponseError
from kairo.interfaces import LLMClient
from kairo.llm import prompts
from kairo.llm.parsing import parse_model
from kairo.models import GeneratedTests, TaskSpec, TestTraceabilityEntry
from kairo.solutions.generator import read_target_files


class _TestsDraft(BaseModel):
    files: dict[str, str]
    run_command: list[str]
    regression_command: list[str] = Field(default_factory=list)
    traceability: list[TestTraceabilityEntry] = Field(default_factory=list)


def assert_safe_relative(path: str) -> None:
    p = PurePosixPath(path)
    if not path or p.is_absolute() or ".." in p.parts or "\\" in path:
        raise LLMResponseError(f"Unsafe test file path from LLM: {path!r}")


class LLMTestGenerator:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def generate(self, spec: TaskSpec, repo_root: Path) -> GeneratedTests:
        files = read_target_files(spec, repo_root)
        raw = self._llm.complete(
            prompts.SYSTEM, prompts.tests_prompt(spec, files), max_tokens=8192
        )
        draft = parse_model(raw, _TestsDraft)
        if not draft.files:
            raise LLMResponseError("LLM returned no test files")
        if not draft.run_command:
            raise LLMResponseError("LLM returned an empty run_command")
        for path in draft.files:
            assert_safe_relative(path)
        traceability = draft.traceability or [
            TestTraceabilityEntry(
                requirement=req,
                acceptance_criterion=spec.acceptance_criteria[idx]
                if idx < len(spec.acceptance_criteria)
                else req,
                category="feature",
            )
            for idx, req in enumerate(spec.detailed_requirements or spec.acceptance_criteria)
        ]
        return GeneratedTests(
            task_id=spec.task_id,
            files=draft.files,
            run_command=draft.run_command,
            generated_by=self._llm.model_name,
            regression_command=draft.regression_command,
            traceability=traceability,
        )
