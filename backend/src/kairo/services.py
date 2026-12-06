"""Composition root: builds the object graph once from Settings."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from kairo.analyzer.python_analyzer import RepositoryAnalyzer
from kairo.config import Settings
from kairo.evidence.store import FileEvidenceStore
from kairo.execution.runner import CommandRunner
from kairo.harbor.cli import HarborCli
from kairo.interfaces import LLMClient
from kairo.llm.client import build_llm_client
from kairo.repositories.manager import RepositoryManager
from kairo.storage import JsonStore


@dataclass
class Services:
    settings: Settings
    repos: RepositoryManager
    analyzer: RepositoryAnalyzer
    llm: LLMClient
    store: JsonStore
    evidence: FileEvidenceStore
    runner: CommandRunner
    harbor_cli: HarborCli


def build_services(settings: Settings) -> Services:
    settings.ensure_dirs()
    runner = CommandRunner(settings.command_timeout_sec, settings.max_command_output_chars)
    return Services(
        settings=settings,
        repos=RepositoryManager(settings),
        analyzer=RepositoryAnalyzer(),
        llm=build_llm_client(settings),
        store=JsonStore(settings.store_dir),
        evidence=FileEvidenceStore(settings.evidence_dir),
        runner=runner,
        harbor_cli=HarborCli(runner, settings.harbor_executable, Path(settings.data_dir)),
    )
