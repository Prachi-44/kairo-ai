"""LLM-backed reference solution generation and diff inspection."""

from __future__ import annotations

import re
from pathlib import Path

from kairo.interfaces import LLMClient
from kairo.llm import prompts
from kairo.llm.parsing import extract_diff
from kairo.models import ReferenceSolution, TaskSpec

MAX_FILE_CHARS = 60_000
_DIFF_FILE_RE = re.compile(r"^diff --git a/.+ b/(.+)$", re.MULTILINE)


def extract_patch_files(patch: str) -> list[str]:
    return list(dict.fromkeys(m.group(1).strip() for m in _DIFF_FILE_RE.finditer(patch)))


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
        raw = self._llm.complete(
            prompts.SYSTEM, prompts.solution_prompt(spec, files), max_tokens=8192
        )
        patch = extract_diff(raw)
        modified = extract_patch_files(patch)
        allowed = set(spec.target_files)
        unrelated = [f for f in modified if allowed and f not in allowed]
        summary = (
            f"Patch touches {len(modified)} file(s): {', '.join(modified)}."
            if modified
            else "Patch parsed."
        )
        return ReferenceSolution(
            task_id=spec.task_id,
            patch=patch,
            generated_by=self._llm.model_name,
            summary=summary,
            modified_files=modified,
            unrelated_files=unrelated,
        )
