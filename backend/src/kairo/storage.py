"""Minimal JSON-file store for models. Single-process, no locking: fine for a hackathon
prototype, replace with a database before any concurrent use."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from kairo.exceptions import KairoError

T = TypeVar("T", bound=BaseModel)
_SAFE = re.compile(r"^[A-Za-z0-9._-]{1,120}$")
_KIND = re.compile(r"^[a-z_]{1,40}$")


class JsonStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _path(self, kind: str, key: str) -> Path:
        if not _KIND.match(kind) or not _SAFE.match(key) or key.startswith("."):
            raise KairoError(f"Unsafe store key: {kind}/{key}")
        return self._root / kind / f"{key}.json"

    def save(self, kind: str, key: str, model: BaseModel) -> None:
        path = self._path(kind, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(model.model_dump_json(indent=2), encoding="utf-8")
        tmp.replace(path)

    def load(self, kind: str, key: str, model_cls: type[T]) -> T | None:
        path = self._path(kind, key)
        if not path.is_file():
            return None
        return model_cls.model_validate_json(path.read_text(encoding="utf-8"))

    def list(self, kind: str, model_cls: type[T]) -> list[T]:
        directory = self._root / kind
        if not directory.is_dir():
            return []
        return [
            model_cls.model_validate_json(p.read_text(encoding="utf-8"))
            for p in sorted(directory.glob("*.json"))
        ]
