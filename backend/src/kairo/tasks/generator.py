"""Repository-grounded opportunity discovery and task generation."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel

from kairo.analyzer.python_analyzer import extract_source_context, find_related_references
from kairo.interfaces import LLMClient
from kairo.llm import prompts
from kairo.llm.parsing import parse_model, parse_model_list
from kairo.models import Opportunity, RepositoryProfile, TaskDraft, TaskSpec, new_id

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "when", "add",
    "support", "feature", "option", "click", "command", "function", "method",
}


class _OpportunityDraft(BaseModel):
    title: str
    rationale: str
    category: str
    target_files: list[str] = []
    extension_point: str = ""
    existing_behavior_evidence: str = ""
    feasibility_notes: str = ""


def slugify(text: str, max_len: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].strip("-") or "task"


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_]{3,}", text.lower()) if t not in _STOPWORDS}


def title_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _select_discovery_files(profile: RepositoryProfile) -> list[str]:
    priority = (
        "core.py", "decorators.py", "types.py", "parser.py",
        "formatting.py", "exceptions.py", "termui.py", "shell_completion.py",
    )
    candidates = [p for p in profile.module_paths if not p.startswith("examples/")]
    ordered: list[str] = []
    for name in priority:
        for path in candidates:
            if path.endswith("/" + name) or path == name:
                ordered.append(path)
    for path in candidates:
        if path not in ordered:
            ordered.append(path)
    return ordered[:8]


class LLMOpportunityDiscoverer:
    def __init__(
        self,
        llm: LLMClient,
        repo_root: Path | None = None,
        existing_titles: Sequence[str] = (),
    ) -> None:
        self._llm = llm
        self._root = repo_root
        self._existing_titles = list(existing_titles)

    def discover(self, profile: RepositoryProfile, *, limit: int = 5) -> list[Opportunity]:
        source_context: dict[str, str] | None = None
        if self._root is not None:
            source_context = extract_source_context(
                self._root,
                _select_discovery_files(profile),
                max_chars_per_file=4500,
                max_total_chars=24000,
            )
        prompt = prompts.discovery_prompt(
            profile,
            limit,
            source_context=source_context,
            existing_titles=self._existing_titles,
        )
        raw = self._llm.complete(prompts.SYSTEM, prompt, max_tokens=4096)
        drafts = parse_model_list(raw, _OpportunityDraft)
        known = {s.file_path for s in profile.python_symbols} | set(profile.module_paths)
        seen_titles = list(self._existing_titles)
        out: list[Opportunity] = []
        for d in drafts:
            if len(out) >= limit:
                break
            if d.category not in {"new_feature", "enhancement", "api_extension"}:
                continue
            targets = [f for f in d.target_files if f in known]
            if not targets:
                continue
            if any(title_similarity(d.title, prev) >= 0.65 for prev in seen_titles):
                continue
            seen_titles.append(d.title)
            keywords = re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", f"{d.title} {d.extension_point}")
            refs, related_tests = find_related_references(profile, self._root, keywords, targets)
            out.append(
                Opportunity(
                    opportunity_id=new_id("opp"),
                    repo_id=profile.repo_id,
                    title=d.title.strip(),
                    rationale=d.rationale.strip(),
                    category=d.category,  # type: ignore[arg-type]
                    target_files=targets,
                    source="llm",
                    extension_point=d.extension_point.strip() or ", ".join(refs[:2]),
                    existing_behavior_evidence=d.existing_behavior_evidence.strip(),
                    supporting_references=refs,
                    related_tests=related_tests,
                    feasibility_notes=d.feasibility_notes.strip(),
                )
            )
        return out


def _compose_instruction(draft: TaskDraft) -> str:
    if len(draft.instruction.strip()) >= 200:
        return draft.instruction.strip()
    parts = [draft.instruction.strip()]
    if draft.problem_statement:
        parts.append(f"Problem statement:\n{draft.problem_statement.strip()}")
    if draft.existing_behavior:
        parts.append(f"Existing behavior:\n{draft.existing_behavior.strip()}")
    if draft.required_new_behavior:
        parts.append(f"Required new behavior:\n{draft.required_new_behavior.strip()}")
    if draft.detailed_requirements:
        parts.append("Requirements:\n" + "\n".join(f"- {r}" for r in draft.detailed_requirements))
    if draft.technical_constraints:
        parts.append("Technical constraints:\n" + "\n".join(f"- {c}" for c in draft.technical_constraints))
    if draft.edge_cases:
        parts.append("Edge cases:\n" + "\n".join(f"- {e}" for e in draft.edge_cases))
    if draft.negative_cases:
        parts.append("Negative cases:\n" + "\n".join(f"- {n}" for n in draft.negative_cases))
    return "\n\n".join(p for p in parts if p)


class LLMTaskGenerator:
    def __init__(self, llm: LLMClient, repo_root: Path | None = None) -> None:
        self._llm = llm
        self._root = repo_root

    def generate(self, opportunity: Opportunity, profile: RepositoryProfile) -> TaskSpec:
        source_context: dict[str, str] | None = None
        related_test_context: dict[str, str] | None = None
        if self._root is not None:
            source_context = extract_source_context(
                self._root,
                opportunity.target_files,
                max_chars_per_file=10000,
                max_total_chars=26000,
            )
            if opportunity.related_tests:
                related_test_context = extract_source_context(
                    self._root,
                    opportunity.related_tests[:2],
                    max_chars_per_file=4000,
                    max_total_chars=8000,
                )
        prompt = prompts.task_prompt(
            opportunity,
            profile,
            source_context=source_context,
            related_test_context=related_test_context,
        )
        raw = self._llm.complete(prompts.SYSTEM, prompt, max_tokens=6144)
        draft = parse_model(raw, TaskDraft)
        known = {s.file_path for s in profile.python_symbols} | set(profile.module_paths)
        valid_targets = [f for f in draft.target_files if not known or f in known]
        if not valid_targets:
            valid_targets = list(opportunity.target_files)
        digest = hashlib.sha256(
            f"{profile.repo_id}|{profile.commit_sha}|{draft.title}".encode()
        ).hexdigest()[:8]
        return TaskSpec(
            task_id=f"{profile.repo_id}-{slugify(draft.title)}-{digest}",
            repo_id=profile.repo_id,
            base_commit=profile.commit_sha,
            opportunity_id=opportunity.opportunity_id,
            title=draft.title.strip(),
            instruction=_compose_instruction(draft),
            acceptance_criteria=[c.strip() for c in draft.acceptance_criteria if c.strip()],
            target_files=valid_targets,
            generated_by=self._llm.model_name,
            problem_statement=draft.problem_statement.strip(),
            existing_behavior=draft.existing_behavior.strip(),
            required_new_behavior=draft.required_new_behavior.strip(),
            detailed_requirements=[r.strip() for r in draft.detailed_requirements if r.strip()],
            technical_constraints=[c.strip() for c in draft.technical_constraints if c.strip()],
            edge_cases=[e.strip() for e in draft.edge_cases if e.strip()],
            negative_cases=[n.strip() for n in draft.negative_cases if n.strip()],
            test_expectations=[t.strip() for t in draft.test_expectations if t.strip()],
            complexity=draft.complexity,
            feasibility_result=draft.feasibility_result.strip(),
        )
