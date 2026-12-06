"""Prompt builders. Prompts include only measured repository facts."""

from __future__ import annotations

import json
from collections.abc import Sequence

from kairo.models import Opportunity, RepositoryProfile, TaskDraft, TaskSpec

SYSTEM = (
    "You are a principal software engineer designing realistic, repository-grounded "
    "feature-development tasks for coding agents. Ground every claim in the supplied "
    "source files and symbols. Never invent file paths, symbols, or behaviors that are "
    "already implemented. Respond strictly in the requested format with no extra commentary."
)


def profile_summary(profile: RepositoryProfile, max_symbols: int = 150) -> str:
    public = [s for s in profile.python_symbols if s.is_public and s.kind != "method"]
    lines = [
        f"repo: {profile.repo_id} @ {profile.commit_sha}",
        f"files by language: {json.dumps(profile.language_file_counts, sort_keys=True)}",
        f"directory summary: {json.dumps(profile.directory_summary, sort_keys=True)}",
        f"dependencies: {', '.join(profile.dependencies[:20]) if profile.dependencies else 'none detected'}",
        f"module files ({len(profile.module_paths)}): {', '.join(profile.module_paths[:40])}",
        f"test files ({len(profile.test_files)}): {', '.join(profile.test_files[:25])}",
        "public top-level symbols (file:line name):",
    ]
    lines += [f"  {s.file_path}:{s.line_start} {s.qualified_name}" for s in public[:max_symbols]]
    if len(public) > max_symbols:
        lines.append(f"  ... {len(public) - max_symbols} more not shown")
    return "\n".join(lines)


def _format_context(title: str, files: dict[str, str] | None) -> str:
    if not files:
        return ""
    blocks = "\n\n".join(f"=== {path} ===\n{text}" for path, text in files.items())
    return f"\n\n{title}:\n{blocks}"


def discovery_prompt(
    profile: RepositoryProfile,
    limit: int,
    *,
    source_context: dict[str, str] | None = None,
    existing_titles: Sequence[str] = (),
) -> str:
    avoid = ""
    if existing_titles:
        avoid = "\nAvoid duplicating these existing tasks:\n" + "\n".join(
            f"- {t}" for t in existing_titles
        )
    return (
        f"{profile_summary(profile)}\n"
        f"{_format_context('Relevant source excerpts', source_context)}\n\n"
        f"Propose up to {limit} meaningfully different feature-development opportunities for this repository. "
        "Before proposing each opportunity, verify against the source excerpts above that the capability "
        "is NOT already implemented, identify the exact class/function extension point, and ensure it can "
        "be implemented cleanly and tested with pytest without external network dependencies.\n"
        f"{avoid}\n\n"
        "Return a JSON array of objects, each with keys:\n"
        "- title (string)\n"
        "- rationale (string: why this adds meaningful functionality)\n"
        "- category (one of: new_feature, enhancement, api_extension)\n"
        "- target_files (list of existing relative file paths from above)\n"
        "- extension_point (string: exact file + class/function/method to extend)\n"
        "- existing_behavior_evidence (string: what the current code actually does)\n"
        "- feasibility_notes (string: why it is feasible without breaking public APIs)"
    )


def task_prompt(
    opportunity: Opportunity,
    profile: RepositoryProfile,
    *,
    source_context: dict[str, str] | None = None,
    related_test_context: dict[str, str] | None = None,
) -> str:
    schema = json.dumps(TaskDraft.model_json_schema(), indent=2)
    return (
        f"{profile_summary(profile)}\n\n"
        f"Selected Opportunity:\n"
        f"- Title: {opportunity.title}\n"
        f"- Category: {opportunity.category}\n"
        f"- Rationale: {opportunity.rationale}\n"
        f"- Target files: {', '.join(opportunity.target_files)}\n"
        f"- Extension point: {opportunity.extension_point}\n"
        f"- Existing behavior evidence: {opportunity.existing_behavior_evidence}\n"
        f"- Supporting references: {', '.join(opportunity.supporting_references)}\n"
        f"- Related tests: {', '.join(opportunity.related_tests)}\n"
        f"- Feasibility notes: {opportunity.feasibility_notes}"
        f"{_format_context('Target source files', source_context)}"
        f"{_format_context('Related existing tests (conventions)', related_test_context)}\n\n"
        "Write a complete, unambiguous engineering task specification for a coding agent. "
        "The instruction and structured fields must describe exact API signatures, existing behavior, "
        "required new behavior, technical constraints, edge cases, negative/error cases, and "
        "test expectations. Do NOT include any patch, unified diff, or solution code.\n"
        f"Return ONE JSON object matching this schema:\n{schema}"
    )


def solution_prompt(spec: TaskSpec, file_contents: dict[str, str]) -> str:
    files = "\n\n".join(f"=== {path} ===\n{text}" for path, text in file_contents.items())
    req_lines = "\n".join(f"- {r}" for r in spec.detailed_requirements)
    edge_lines = "\n".join(f"- {e}" for e in spec.edge_cases)
    neg_lines = "\n".join(f"- {n}" for n in spec.negative_cases)
    extra = ""
    if req_lines:
        extra += f"\n\nDetailed requirements:\n{req_lines}"
    if edge_lines:
        extra += f"\n\nEdge cases:\n{edge_lines}"
    if neg_lines:
        extra += f"\n\nNegative cases:\n{neg_lines}"
    return (
        f"Task: {spec.title}\n\n{spec.instruction}\n\nAcceptance criteria:\n"
        + "\n".join(f"- {c}" for c in spec.acceptance_criteria)
        + extra
        + f"\n\nCurrent files:\n{files}\n\n"
        "Return the complete implementation as a single unified diff (git format, starting "
        "with 'diff --git') that applies cleanly to these files. No prose."
    )


def tests_prompt(spec: TaskSpec, file_contents: dict[str, str]) -> str:
    files = "\n\n".join(f"=== {path} ===\n{text}" for path, text in file_contents.items())
    exp_lines = "\n".join(f"- {t}" for t in spec.test_expectations)
    edge_lines = "\n".join(f"- {e}" for e in spec.edge_cases)
    neg_lines = "\n".join(f"- {n}" for n in spec.negative_cases)
    extra = ""
    if exp_lines:
        extra += f"\n\nTest expectations:\n{exp_lines}"
    if edge_lines:
        extra += f"\n\nEdge cases to cover:\n{edge_lines}"
    if neg_lines:
        extra += f"\n\nNegative/error cases to cover:\n{neg_lines}"
    return (
        f"Task: {spec.title}\n\n{spec.instruction}\n\nAcceptance criteria:\n"
        + "\n".join(f"- {c}" for c in spec.acceptance_criteria)
        + extra
        + f"\n\nCurrent files:\n{files}\n\n"
        "Write comprehensive, independent automated tests covering new behavior, regression, "
        "edge cases, and negative cases. Tests must fail on the current baseline code and pass on a "
        "correct implementation. Do not copy implementation logic into tests. "
        'Return JSON: {"files": {path: content}, "run_command": [argv...]}. '
        "Paths must be relative. run_command is an argv list, not a shell string."
    )
