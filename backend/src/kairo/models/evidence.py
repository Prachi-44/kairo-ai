from datetime import datetime

from kairo.models.common import KairoModel


class CommandEvidence(KairoModel):
    """A real subprocess execution. Every field is captured, never synthesized."""

    argv: list[str]
    cwd: str
    exit_code: int | None  # None when the process timed out or could not start
    stdout: str
    stderr: str
    started_at: datetime
    duration_sec: float
    timed_out: bool = False
    output_truncated: bool = False


class EvidenceRecord(KairoModel):
    evidence_id: str
    task_id: str
    stage: str
    kind: str
    created_at: datetime
    sha256: str  # hash of the canonical JSON payload stored at relative_path
    relative_path: str
