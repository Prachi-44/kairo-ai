import json

from kairo.analyzer.python_analyzer import RepositoryAnalyzer
from kairo.models import RepositoryRecord
from kairo.tasks.generator import LLMOpportunityDiscoverer, LLMTaskGenerator


class _FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.prompts: list[str] = []

    @property
    def model_name(self) -> str:
        return "fake:model"

    def complete(self, system: str, prompt: str, *, max_tokens: int = 4096) -> str:
        self.prompts.append(prompt)
        return self._responses.pop(0)


def _setup_repo(tmp_path):
    pkg = tmp_path / "src" / "demo"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "core.py").write_text(
        "class Command:\n    def invoke(self, ctx):\n        return None\n"
    )
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_core.py").write_text("def test_command():\n    assert True\n")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nrequires-python = ">=3.11"\ndependencies = ["typing-extensions"]\n'
    )
    rec = RepositoryRecord(
        repo_id="demo", url="https://example.invalid", local_path=str(tmp_path), commit_sha="abc1234"
    )
    return rec, RepositoryAnalyzer().analyze(rec)


def test_discovery_grounds_references_and_filters_duplicates_and_bad_paths(tmp_path):
    _, profile = _setup_repo(tmp_path)
    payload = json.dumps([
        {
            "title": "Add Command dry_run hook",
            "rationale": "Allows inspecting invocation without side effects.",
            "category": "enhancement",
            "target_files": ["src/demo/core.py", "src/demo/nonexistent.py"],
            "extension_point": "Command.invoke",
            "existing_behavior_evidence": "Command.invoke runs callback directly.",
            "feasibility_notes": "Backward compatible keyword flag.",
        },
        {
            "title": "Add Command dry_run hook support",  # near-duplicate of first
            "rationale": "Duplicate",
            "category": "enhancement",
            "target_files": ["src/demo/core.py"],
        },
        {
            "title": "Invalid path opportunity",
            "rationale": "Should be dropped because file does not exist.",
            "category": "new_feature",
            "target_files": ["src/demo/ghost.py"],
        },
    ])
    llm = _FakeLLM([payload])
    opps = LLMOpportunityDiscoverer(llm, repo_root=tmp_path).discover(profile, limit=5)
    assert len(opps) == 1
    opp = opps[0]
    assert opp.target_files == ["src/demo/core.py"]
    assert opp.extension_point == "Command.invoke"
    assert any("src/demo/core.py" in r for r in opp.supporting_references)
    assert "tests/test_core.py" in opp.related_tests
    assert "class Command:" in llm.prompts[0]


def test_task_generator_populates_all_structured_fields(tmp_path):
    _, profile = _setup_repo(tmp_path)
    opp_raw = json.dumps([
        {
            "title": "Add Command dry_run hook",
            "rationale": "Allows inspecting invocation without side effects.",
            "category": "enhancement",
            "target_files": ["src/demo/core.py"],
            "extension_point": "Command.invoke",
            "existing_behavior_evidence": "Command.invoke returns None.",
            "feasibility_notes": "Simple extension.",
        }
    ])
    task_raw = json.dumps({
        "title": "Add Command dry_run parameter",
        "instruction": "Implement dry_run support on Command.invoke so callers can validate execution without side effects. " * 3,
        "problem_statement": "Callers cannot preview Command invocation.",
        "existing_behavior": "Command.invoke executes immediately.",
        "required_new_behavior": "Command.invoke accepts dry_run=False and skips callback when True.",
        "detailed_requirements": ["Add dry_run keyword parameter", "Return dry-run metadata"],
        "acceptance_criteria": [
            "dry_run=False preserves existing behavior",
            "dry_run=True skips callback execution",
            "Invalid dry_run type raises TypeError",
        ],
        "target_files": ["src/demo/core.py"],
        "technical_constraints": ["Preserve existing positional signature"],
        "edge_cases": ["Command with no callback"],
        "negative_cases": ["Non-boolean dry_run raises TypeError"],
        "test_expectations": ["Unit tests verify callback not invoked in dry_run"],
        "complexity": "low",
        "feasibility_result": "Feasible within Command.invoke",
    })
    llm = _FakeLLM([opp_raw, task_raw])
    opps = LLMOpportunityDiscoverer(llm, repo_root=tmp_path).discover(profile, limit=3)
    spec = LLMTaskGenerator(llm, repo_root=tmp_path).generate(opps[0], profile)
    assert spec.problem_statement
    assert spec.existing_behavior
    assert spec.required_new_behavior
    assert len(spec.detailed_requirements) == 2
    assert len(spec.technical_constraints) == 1
    assert len(spec.edge_cases) == 1
    assert len(spec.negative_cases) == 1
    assert len(spec.test_expectations) == 1
    assert spec.complexity == "low"
    assert spec.feasibility_result
