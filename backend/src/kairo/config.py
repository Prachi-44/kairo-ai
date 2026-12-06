"""Configuration from environment variables only. No secrets live in code."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from kairo.exceptions import ConfigError


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if value <= 0:
        raise ConfigError(f"{name} must be positive, got {value}")
    return value


@dataclass(frozen=True)
class Settings:
    env: str = "development"
    log_level: str = "INFO"
    data_dir: Path = Path("./var")
    command_timeout_sec: int = 600
    max_command_output_chars: int = 200_000
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)
    # Harbor: executable name or path. Version series is enforced by HarborCli.
    harbor_executable: str = "harbor"
    # LLM: provider-agnostic.
    llm_provider: str | None = None
    llm_model: str | None = None
    # repr=False keeps the key out of logs and tracebacks.
    llm_api_key: str | None = field(default=None, repr=False)
    llm_base_url: str | None = None
    llm_timeout_sec: int = 120
    llm_max_retries: int = 2

    @property
    def repos_dir(self) -> Path:
        return self.data_dir / "repos"

    @property
    def workspaces_dir(self) -> Path:
        return self.data_dir / "workspaces"

    @property
    def evidence_dir(self) -> Path:
        return self.data_dir / "evidence"

    @property
    def store_dir(self) -> Path:
        return self.data_dir / "store"

    @property
    def harbor_tasks_dir(self) -> Path:
        return self.data_dir / "harbor_tasks"

    @classmethod
    def from_env(cls) -> "Settings":
        origins = os.environ.get("KAIRO_CORS_ORIGINS", "http://localhost:5173")
        return cls(
            env=os.environ.get("KAIRO_ENV", "development"),
            log_level=os.environ.get("KAIRO_LOG_LEVEL", "INFO").upper(),
            data_dir=Path(os.environ.get("KAIRO_DATA_DIR", "./var")).resolve(),
            command_timeout_sec=_int("KAIRO_COMMAND_TIMEOUT_SEC", 600),
            max_command_output_chars=_int("KAIRO_MAX_COMMAND_OUTPUT_CHARS", 200_000),
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
            harbor_executable=os.environ.get("KAIRO_HARBOR_EXECUTABLE", "harbor"),
            llm_provider=os.environ.get("KAIRO_LLM_PROVIDER") or None,
            llm_model=os.environ.get("KAIRO_LLM_MODEL") or None,
            llm_api_key=os.environ.get("KAIRO_LLM_API_KEY") or None,
            llm_base_url=os.environ.get("KAIRO_LLM_BASE_URL") or None,
            llm_timeout_sec=_int("KAIRO_LLM_TIMEOUT_SEC", 120),
            llm_max_retries=_int("KAIRO_LLM_MAX_RETRIES", 2),
        )

    def ensure_dirs(self) -> None:
        for path in (
            self.repos_dir,
            self.workspaces_dir,
            self.evidence_dir,
            self.store_dir,
            self.harbor_tasks_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)
