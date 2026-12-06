"""Prompt builders. Prompts include only measured repository facts."""

from __future__ import annotations

import json

from kairo.models import Opportunity, RepositoryProfile, TaskDraft, TaskSpec

SYSTEM = (
    "You are an expert software engineer designing realistic feature-development tasks "
    "for coding agents. Respond with the requested format only, no commentary."
)


def profile_summary(profile: RepositoryProfile, max_symbols: int = 150) -> str:
    public = [s for s in profile.python_symbols if s.is_public and s.kind != "method"]
    lines = [
        f"repo: {profile.repo_id} @ {profile.commit_sha}",
        f"files by language: {json.dumps(profile.language_file_counts, sort_keys=True)}",
        f"test files: {len(profile.test_files)}",
        "public top-level symbols (file:line name):",
    ]
    lines += [f"  {s.file_path}:{s.line_start} {s.qualified_name}" for s in public[:max_symbols]]
    if len(public) > max_symbols:
        lines.append(f"  ... {len(public) - max_symbols} more not shown")
    return "\n".join(lines)


def discovery_prompt(profile: RepositoryProfile, limit: int) -> str:
    return (
        f"{profile_summary(profile)}\n\n"
        f"Propose up to {limit} feature-development opportunities for this repository. "
        "Each must be a self-contained new feature or enhancement that can be implemented "
        "and verified with automated tests, and must touch existing files listed above. "
        "Return a JSON array of objects with keys: title, rationale, category "
        "(one of new_feature, enhancement, api_extension), target_files (list of paths)."
    )


def task_prompt(opportunity: Opportunity, profile: RepositoryProfile) -> str:
    schema = json.dumps(TaskDraft.model_json_schema(), indent=2)
    return (
        f"{profile_summary(profile)}\n\n"
        f"Opportunity: {opportunity.title}\nRationale: {opportunity.rationale}\n"
        f"Candidate files: {', '.join(opportunity.target_files)}\n\n"
        "Write a task for a coding agent. The instruction must describe the desired behavior "
        "and acceptance criteria, must not contain a diff or the implementation, and must be "
        "understandable without seeing hidden tests. Return one JSON object matching this "
        f"schema:\n{schema}"
    )


def solution_prompt(spec: TaskSpec, file_contents: dict[str, str]) -> str:
    files = "\n\n".join(f"=== {path} ===\n{text}" for path, text in file_contents.items())
    return (
        f"Task: {spec.title}\n\n{spec.instruction}\n\nAcceptance criteria:\n"
        + "\n".join(f"- {c}" for c in spec.acceptance_criteria)
        + f"\n\nCurrent files:\n{files}\n\n"
        "Return the complete implementation as a single unified diff (git format, starting "
        "with 'diff --git') that applies to these files. No prose."
    )


def tests_prompt(spec: TaskSpec, file_contents: dict[str, str]) -> str:
    files = "\n\n".join(f"=== {path} ===\n{text}" for path, text in file_contents.items())
    return (
        f"Task: {spec.title}\n\n{spec.instruction}\n\nAcceptance criteria:\n"
        + "\n".join(f"- {c}" for c in spec.acceptance_criteria)
        + f"\n\nCurrent files:\n{files}\n\n"
        "Write automated tests that fail on the current code and pass on a correct "
        "implementation. Return JSON: {\"files\": {path: content}, \"run_command\": [argv...]}. "
        "Paths must be relative. run_command is an argv list, not a shell string."
    )
