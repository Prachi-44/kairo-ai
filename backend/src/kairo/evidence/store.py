"""File-backed evidence store. Each record is a JSON file plus a SHA-256 of its payload."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from pydantic import BaseModel

from kairo.exceptions import EvidenceError
from kairo.models import EvidenceRecord, new_id, utcnow

_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,120}$")


def _canonical(payload: BaseModel) -> bytes:
    data = payload.model_dump(mode="json")
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")


class FileEvidenceStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _task_dir(self, task_id: str) -> Path:
        if not _SAFE_ID.match(task_id):
            raise EvidenceError(f"Unsafe task id: {task_id!r}")
        return self._root / task_id

    def record_model(
        self, task_id: str, stage: str, kind: str, payload: BaseModel
    ) -> EvidenceRecord:
        directory = self._task_dir(task_id)
        directory.mkdir(parents=True, exist_ok=True)
        body = _canonical(payload)
        evidence_id = new_id("ev")
        rel = f"{task_id}/{evidence_id}.json"
        (self._root / rel).write_bytes(body)
        record = EvidenceRecord(
            evidence_id=evidence_id,
            task_id=task_id,
            stage=stage,
            kind=kind,
            created_at=utcnow(),
            sha256=hashlib.sha256(body).hexdigest(),
            relative_path=rel,
        )
        (directory / f"{evidence_id}.record.json").write_text(
            record.model_dump_json(indent=2), encoding="utf-8"
        )
        return record

    def list_for_task(self, task_id: str) -> list[EvidenceRecord]:
        directory = self._task_dir(task_id)
        if not directory.is_dir():
            return []
        records = [
            EvidenceRecord.model_validate_json(p.read_text(encoding="utf-8"))
            for p in sorted(directory.glob("*.record.json"))
        ]
        return sorted(records, key=lambda r: r.created_at)

    def verify(self, record: EvidenceRecord) -> bool:
        path = self._root / record.relative_path
        if not path.is_file():
            return False
        return hashlib.sha256(path.read_bytes()).hexdigest() == record.sha256

    def load_payload(self, record: EvidenceRecord) -> dict[str, object]:
        path = self._root / record.relative_path
        if not path.is_file():
            raise EvidenceError(f"Missing evidence file: {record.relative_path}")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != record.sha256:
            raise EvidenceError(f"Evidence SHA-256 mismatch for {record.evidence_id}")
        return json.loads(raw.decode("utf-8"))
