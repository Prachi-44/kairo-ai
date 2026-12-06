"""LLM-backed reference solution generation (scaffold).

Implemented: prompt assembly, diff extraction, path-safe file reading.
Not verified: that the patch applies or passes tests. execution.validator does that.
"""

from __future__ import annotations

from pathlib import Path

from kairo.interfaces import LLMClient
from kairo.llm import prompts
from kairo.llm.parsing import extract_diff
from kairo.models import ReferenceSolution, TaskSpec

MAX_FILE_CHARS = 60_000


def read_target_files(spec: TaskSpec, repo_root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    root = repo_root.resolve()
    for rel in spec.target_files:
        path = (root / rel).resolve()
        if root not in path.parents or not path.is_file():
            continue
        out[rel] = path.read_text(encoding="utf-8", errors="replace")[:MAX_FILE_CHARS]
    return out


class LLMSolutionGenerator:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def generate(self, spec: TaskSpec, repo_root: Path) -> ReferenceSolution:
        files = read_target_files(spec, repo_root)
        raw = self._llm.complete(prompts.SYSTEM, prompts.solution_prompt(spec, files),
                                 max_tokens=8192)
        return ReferenceSolution(
            task_id=spec.task_id, patch=extract_diff(raw), generated_by=self._llm.model_name
        )
