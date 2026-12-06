import uuid
from datetime import datetime, timezone
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class KairoModel(BaseModel):
    """Base for all cross-module data. Unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")


class ImplementationStatus(StrEnum):
    IMPLEMENTED = "implemented"  # working code plus unit tests written
    SCAFFOLDED = "scaffolded"  # interfaces/partial logic; needs work or live verification
    NOT_IMPLEMENTED = "not_implemented"
