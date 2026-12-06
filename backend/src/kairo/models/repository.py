from datetime import datetime

from pydantic import Field

from kairo.models.common import KairoModel, utcnow


class ApprovedRepository(KairoModel):
    repo_id: str
    name: str
    url: str
    primary_language: str
    is_initial_target: bool = False


class RepositoryRecord(KairoModel):
    repo_id: str
    url: str
    local_path: str
    commit_sha: str
    cloned_at: datetime = Field(default_factory=utcnow)
