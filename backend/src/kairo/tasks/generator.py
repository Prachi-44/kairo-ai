"""LLM-backed opportunity discovery and task generation.

Prompt building and response validation are implemented. They do nothing useful until an
LLM provider adapter exists (see kairo/llm/client.py).
"""

from __future__ import annotations

import hashlib
import re

from pydantic import BaseModel

from kairo.interfaces import LLMClient
from kairo.llm import prompts
from kairo.llm.parsing import parse_model, parse_model_list
from kairo.models import Opportunity, RepositoryProfile, TaskDraft, TaskSpec, new_id


class _OpportunityDraft(BaseModel):
    title: str
    rationale: str
    category: str
    target_files: list[str] = []


def slugify(text: str, max_len: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].strip("-") or "task"


class LLMOpportunityDiscoverer:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def discover(self, profile: RepositoryProfile, *, limit: int = 5) -> list[Opportunity]:
        raw = self._llm.complete(prompts.SYSTEM, prompts.discovery_prompt(profile, limit))
        drafts = parse_model_list(raw, _OpportunityDraft)
        known = {s.file_path for s in profile.python_symbols}
        out: list[Opportunity] = []
        for d in drafts[:limit]:
            if d.category not in {"new_feature", "enhancement", "api_extension"}:
                continue
            targets = [f for f in d.target_files if f in known]  # drop invented paths
            out.append(
                Opportunity(
                    opportunity_id=new_id("opp"),
                    repo_id=profile.repo_id,
                    title=d.title,
                    rationale=d.rationale,
                    category=d.category,  # type: ignore[arg-type]
                    target_files=targets,
                    source="llm",
                )
            )
        return out


class LLMTaskGenerator:
    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm

    def generate(self, opportunity: Opportunity, profile: RepositoryProfile) -> TaskSpec:
        raw = self._llm.complete(prompts.SYSTEM, prompts.task_prompt(opportunity, profile))
        draft = parse_model(raw, TaskDraft)
        digest = hashlib.sha256(
            f"{profile.repo_id}|{profile.commit_sha}|{draft.title}".encode()
        ).hexdigest()[:8]
        return TaskSpec(
            task_id=f"{profile.repo_id}-{slugify(draft.title)}-{digest}",
            repo_id=profile.repo_id,
            base_commit=profile.commit_sha,
            opportunity_id=opportunity.opportunity_id,
            title=draft.title,
            instruction=draft.instruction,
            acceptance_criteria=draft.acceptance_criteria,
            target_files=draft.target_files,
            generated_by=self._llm.model_name,
        )
