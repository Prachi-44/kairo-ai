"""LLM-backed test generation (scaffold).

Implemented: prompt assembly, response validation, path safety.
Not verified: that generated tests fail before and pass after the reference solution.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from pydantic import BaseModel

from kairo.exceptions import LLMResponseError
from kairo.interfaces import LLMClient
from kairo.llm import prompts
from kairo.llm.parsing import parse_model
from kairo.models import GeneratedTests, TaskSpec
from kairo.solutions.generator import read_target_files


class _TestsDraft(BaseModel):
    files: dict[str, str]
    run_command: list[str]


def assert_safe_relative(path: str) -> None:
    p = PurePosixPath(path)
    if not path or p.is_absolute() or ".." in p.parts or "\\" in path:
        raise LLMResponseError(f"Unsafe test file path from LLM: {path!r}")


class LLMTestGenerator:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def generate(self, spec: TaskSpec, repo_root: Path) -> GeneratedTests:
        files = read_target_files(spec, repo_root)
        raw = self._llm.complete(prompts.SYSTEM, prompts.tests_prompt(spec, files),
                                 max_tokens=8192)
        draft = parse_model(raw, _TestsDraft)
        if not draft.files:
            raise LLMResponseError("LLM returned no test files")
        if not draft.run_command:
            raise LLMResponseError("LLM returned an empty run_command")
        for path in draft.files:
            assert_safe_relative(path)
        return GeneratedTests(
            task_id=spec.task_id,
            files=draft.files,
            run_command=draft.run_command,
            generated_by=self._llm.model_name,
        )
