from datetime import datetime
from typing import Literal

from pydantic import Field

from kairo.models.common import KairoModel, utcnow


class SourceSymbol(KairoModel):
    kind: Literal["function", "class", "method"]
    name: str
    qualified_name: str
    file_path: str  # relative to repository root, POSIX separators
    line_start: int
    line_end: int
    is_public: bool
    has_docstring: bool
    arg_count: int | None = None


class RepositoryProfile(KairoModel):
    """Measured facts only. Nothing here is estimated or scored."""

    repo_id: str
    commit_sha: str
    analyzed_at: datetime = Field(default_factory=utcnow)
    language_file_counts: dict[str, int] = Field(default_factory=dict)
    language_line_counts: dict[str, int] = Field(default_factory=dict)
    python_packages: list[str] = Field(default_factory=list)
    python_symbols: list[SourceSymbol] = Field(default_factory=list)
    test_files: list[str] = Field(default_factory=list)
    module_paths: list[str] = Field(default_factory=list)
    directory_summary: dict[str, int] = Field(default_factory=dict)
    dependencies: list[str] = Field(default_factory=list)
    parse_errors: list[str] = Field(default_factory=list)
    symbol_extraction_language: str | None = None  # None when no extractor ran


class Opportunity(KairoModel):
    opportunity_id: str
    repo_id: str
    title: str
    rationale: str
    category: Literal["new_feature", "enhancement", "api_extension"]
    target_files: list[str] = Field(default_factory=list)
    source: Literal["llm", "manual"]
    extension_point: str = ""
    existing_behavior_evidence: str = ""
    supporting_references: list[str] = Field(default_factory=list)
    related_tests: list[str] = Field(default_factory=list)
    feasibility_notes: str = ""
