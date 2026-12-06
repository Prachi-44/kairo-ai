from kairo.analyzer.python_analyzer import RepositoryAnalyzer, is_test_file
from kairo.models import RepositoryRecord


def _record(path):
    return RepositoryRecord(repo_id="demo", url="https://example.invalid", local_path=str(path),
                            commit_sha="abc1234")


def test_extracts_symbols_and_tests(tmp_path):
    pkg = tmp_path / "src" / "demo"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "core.py").write_text(
        'def public(a, b=1, *args, **kw):\n    """doc"""\n\n'
        "def _private():\n    pass\n\n"
        "class Thing:\n    def method(self):\n        pass\n"
    )
    (pkg / "broken.py").write_text("def (:\n")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_core.py").write_text("def test_x():\n    assert True\n")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "skip.py").write_text("x = 1\n")

    profile = RepositoryAnalyzer().analyze(_record(tmp_path))

    by_name = {s.qualified_name: s for s in profile.python_symbols}
    assert by_name["public"].arg_count == 4
    assert by_name["public"].has_docstring is True
    assert by_name["_private"].is_public is False
    assert by_name["Thing"].kind == "class"
    assert by_name["Thing.method"].kind == "method"
    assert profile.test_files == ["tests/test_core.py"]
    assert any("broken.py" in e for e in profile.parse_errors)
    assert "src/demo" in profile.python_packages
    assert not any("node_modules" in s.file_path for s in profile.python_symbols)
    assert profile.language_file_counts["python"] == 4  # init, core, broken, test_core


def test_non_python_repo_has_inventory_only(tmp_path):
    (tmp_path / "a.ts").write_text("export const a = 1;\n")
    profile = RepositoryAnalyzer().analyze(_record(tmp_path))
    assert profile.language_file_counts == {"typescript": 1}
    assert profile.python_symbols == []
    assert profile.symbol_extraction_language is None


def test_is_test_file():
    assert is_test_file("tests/test_a.py")
    assert is_test_file("pkg/a_test.py")
    assert is_test_file("src/a.spec.ts")
    assert not is_test_file("src/click/core.py")


def test_extracts_dependencies_and_module_paths(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="x"\nrequires-python=">=3.11"\ndependencies=["click>=8.0"]\n'
    )
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("def run():\n    pass\n")
    profile = RepositoryAnalyzer().analyze(_record(tmp_path))
    assert "click>=8.0" in profile.dependencies
    assert "python>=3.11" in profile.dependencies
    assert profile.module_paths == ["src/app.py"]
    assert profile.directory_summary["src"] == 1
