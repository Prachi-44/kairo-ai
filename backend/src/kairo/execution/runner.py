"""Subprocess runner that records what actually happened.

WARNING: this is NOT a sandbox. It runs commands directly on the host. Untrusted
LLM-generated code must only be executed inside an isolated environment (for example the
Harbor task container). Variables prefixed KAIRO_ are removed from the child environment so
secrets such as KAIRO_LLM_API_KEY are never exposed to executed code.
"""

from __future__ import annotations

import logging
import os
import subprocess
import time
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path

from kairo.models import CommandEvidence

logger = logging.getLogger(__name__)


def _clean_env(extra: Mapping[str, str] | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("KAIRO_")}
    if extra:
        env.update(extra)
    return env


def _to_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value


class CommandRunner:
    def __init__(self, default_timeout_sec: int = 600, max_output_chars: int = 200_000) -> None:
        self._timeout = default_timeout_sec
        self._max = max_output_chars

    def run(
        self,
        argv: Sequence[str],
        cwd: Path,
        *,
        timeout_sec: int | None = None,
        env: Mapping[str, str] | None = None,
        stdin_text: str | None = None,
    ) -> CommandEvidence:
        started = datetime.now(timezone.utc)
        t0 = time.monotonic()
        timed_out = False
        exit_code: int | None
        try:
            proc = subprocess.run(
                list(argv),
                cwd=cwd,
                env=_clean_env(env),
                input=stdin_text,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout_sec or self._timeout,
                check=False,
            )
            exit_code, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            timed_out, exit_code = True, None
            out, err = _to_text(exc.stdout), _to_text(exc.stderr)
        except OSError as exc:  # executable missing, bad cwd, permissions
            exit_code, out, err = None, "", f"failed to start: {exc}"
        truncated = len(out) > self._max or len(err) > self._max
        logger.debug("ran %s -> exit=%s timed_out=%s", list(argv)[:3], exit_code, timed_out)
        return CommandEvidence(
            argv=list(argv),
            cwd=str(cwd),
            exit_code=exit_code,
            stdout=out[-self._max:],
            stderr=err[-self._max:],
            started_at=started,
            duration_sec=round(time.monotonic() - t0, 3),
            timed_out=timed_out,
            output_truncated=truncated,
        )
