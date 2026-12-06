"""Approved-repository allowlist and git checkout management."""

from __future__ import annotations

import logging
import re
import subprocess
from pathlib import Path

from kairo.config import Settings
from kairo.exceptions import RepositoryError, RepositoryNotApprovedError
from kairo.models import ApprovedRepository, RepositoryRecord

logger = logging.getLogger(__name__)

APPROVED_REPOSITORIES: tuple[ApprovedRepository, ...] = (
    ApprovedRepository(
        repo_id="click",
        name="pallets/click",
        url="https://github.com/pallets/click",
        primary_language="python",
        is_initial_target=True,
    ),
    ApprovedRepository(
        repo_id="zod",
        name="colinhacks/zod",
        url="https://github.com/colinhacks/zod",
        primary_language="typescript",
    ),
    ApprovedRepository(
        repo_id="jsoncpp",
        name="open-source-parsers/jsoncpp",
        url="https://github.com/open-source-parsers/jsoncpp",
        primary_language="cpp",
    ),
)

_COMMIT_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")


def normalize_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    return cleaned.lower()


class RepositoryManager:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._by_id = {r.repo_id: r for r in APPROVED_REPOSITORIES}

    def list_approved(self) -> list[ApprovedRepository]:
        return list(APPROVED_REPOSITORIES)

    def get_approved(self, repo_id: str) -> ApprovedRepository:
        try:
            return self._by_id[repo_id]
        except KeyError:
            raise RepositoryNotApprovedError(f"Repository {repo_id!r} is not approved") from None

    def resolve_url(self, url: str) -> ApprovedRepository:
        wanted = normalize_url(url)
        for repo in APPROVED_REPOSITORIES:
            if normalize_url(repo.url) == wanted:
                return repo
        raise RepositoryNotApprovedError(f"URL {url!r} is not an approved repository")

    def local_path(self, repo_id: str) -> Path:
        self.get_approved(repo_id)
        return self._settings.repos_dir / repo_id

    def clone(self, repo_id: str, commit: str | None = None) -> RepositoryRecord:
        repo = self.get_approved(repo_id)
        if commit is not None and not _COMMIT_RE.match(commit):
            raise RepositoryError("commit must be a 7-40 character hex SHA")
        target = self.local_path(repo_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        if (target / ".git").exists():
            logger.info("Fetching existing checkout for %s", repo_id)
            self._git(["fetch", "--all", "--tags", "--prune"], cwd=target)
        else:
            logger.info("Cloning %s", repo.url)
            self._git(["clone", "--", repo.url, str(target)], cwd=target.parent)
        if commit is not None:
            self._git(["checkout", "--detach", commit], cwd=target)
        sha = self._git(["rev-parse", "HEAD"], cwd=target).strip()
        return RepositoryRecord(
            repo_id=repo_id, url=repo.url, local_path=str(target), commit_sha=sha
        )

    def get_record(self, repo_id: str) -> RepositoryRecord | None:
        repo = self.get_approved(repo_id)
        target = self.local_path(repo_id)
        if not (target / ".git").exists():
            return None
        sha = self._git(["rev-parse", "HEAD"], cwd=target).strip()
        return RepositoryRecord(
            repo_id=repo_id, url=repo.url, local_path=str(target), commit_sha=sha
        )

    def _git(self, args: list[str], cwd: Path) -> str:
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=self._settings.command_timeout_sec,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RepositoryError(f"git {args[0]} failed to run: {exc}") from exc
        if proc.returncode != 0:
            raise RepositoryError(f"git {args[0]} failed: {proc.stderr.strip()[:500]}")
        return proc.stdout
