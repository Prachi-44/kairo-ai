"""Repository inventory and Python symbol extraction using only the standard library.

Everything reported is measured from files on disk. TypeScript and C++ repositories
get a language inventory only; symbol extraction for them is not implemented.
"""

from __future__ import annotations

import ast
import logging
from pathlib import Path

from kairo.exceptions import AnalysisError
from kairo.models import RepositoryProfile, RepositoryRecord, SourceSymbol

logger = logging.getLogger(__name__)

SKIP_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "build", "dist",
    ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".eggs",
}

LANGUAGE_BY_SUFFIX = {
    ".py": "python",
    ".ts": "typescript", ".tsx": "typescript",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript",
    ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp", ".h": "cpp", ".hpp": "cpp",
    ".c": "c",
}

MAX_PARSE_BYTES = 2_000_000


def detect_language(path: Path) -> str | None:
    return LANGUAGE_BY_SUFFIX.get(path.suffix.lower())


def iter_source_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts[:-1]):
            continue
        yield path


def is_test_file(rel_path: str) -> bool:
    parts = rel_path.split("/")
    name = parts[-1]
    return (
        any(p in {"tests", "test"} for p in parts[:-1])
        or name.startswith("test_")
        or name.endswith("_test.py")
        or name.endswith((".test.ts", ".spec.ts", ".test.tsx"))
    )


def _arg_count(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    a = node.args
    return len(a.posonlyargs) + len(a.args) + len(a.kwonlyargs) + bool(a.vararg) + bool(a.kwarg)


class _SymbolVisitor(ast.NodeVisitor):
    def __init__(self, rel_path: str) -> None:
        self.rel_path = rel_path
        self.symbols: list[SourceSymbol] = []
        self._stack: list[tuple[str, str]] = []  # (kind, name)

    def _qualname(self, name: str) -> str:
        return ".".join([n for _, n in self._stack] + [name])

    def _add(self, node, kind: str, name: str, arg_count: int | None) -> None:
        self.symbols.append(
            SourceSymbol(
                kind=kind,  # type: ignore[arg-type]
                name=name,
                qualified_name=self._qualname(name),
                file_path=self.rel_path,
                line_start=node.lineno,
                line_end=getattr(node, "end_lineno", node.lineno) or node.lineno,
                is_public=not name.startswith("_"),
                has_docstring=ast.get_docstring(node) is not None,
                arg_count=arg_count,
            )
        )

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._add(node, "class", node.name, None)
        self._stack.append(("class", node.name))
        self.generic_visit(node)
        self._stack.pop()

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        in_class = bool(self._stack) and self._stack[-1][0] == "class"
        self._add(node, "method" if in_class else "function", node.name, _arg_count(node))
        self._stack.append(("function", node.name))
        self.generic_visit(node)
        self._stack.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func


class RepositoryAnalyzer:
    def analyze(self, record: RepositoryRecord) -> RepositoryProfile:
        root = Path(record.local_path)
        if not root.is_dir():
            raise AnalysisError(f"Repository path does not exist: {root}")

        file_counts: dict[str, int] = {}
        line_counts: dict[str, int] = {}
        symbols: list[SourceSymbol] = []
        test_files: list[str] = []
        packages: list[str] = []
        errors: list[str] = []

        for path in iter_source_files(root):
            rel = path.relative_to(root).as_posix()
            if path.name == "__init__.py":
                packages.append(path.parent.relative_to(root).as_posix())
            lang = detect_language(path)
            if lang is None:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                errors.append(f"{rel}: unreadable ({exc})")
                continue
            file_counts[lang] = file_counts.get(lang, 0) + 1
            line_counts[lang] = line_counts.get(lang, 0) + text.count("\n") + (
                0 if text.endswith("\n") or not text else 1
            )
            if is_test_file(rel):
                test_files.append(rel)
            if lang == "python" and len(text) <= MAX_PARSE_BYTES:
                try:
                    tree = ast.parse(text, filename=rel)
                except SyntaxError as exc:
                    errors.append(f"{rel}: syntax error at line {exc.lineno}")
                    continue
                visitor = _SymbolVisitor(rel)
                visitor.visit(tree)
                symbols.extend(visitor.symbols)

        logger.info(
            "Analyzed %s: %s files, %s python symbols", record.repo_id,
            sum(file_counts.values()), len(symbols),
        )
        return RepositoryProfile(
            repo_id=record.repo_id,
            commit_sha=record.commit_sha,
            language_file_counts=file_counts,
            language_line_counts=line_counts,
            python_packages=sorted(set(packages)),
            python_symbols=symbols,
            test_files=sorted(test_files),
            parse_errors=errors,
            symbol_extraction_language="python" if file_counts.get("python") else None,
        )
