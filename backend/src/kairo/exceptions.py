"""Exception hierarchy. Every error raised on purpose derives from KairoError."""


class KairoError(Exception):
    """Base class. `code` is a stable machine-readable identifier used by the API."""

    code = "kairo_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ConfigError(KairoError):
    code = "config_error"


class RepositoryNotApprovedError(KairoError):
    code = "repository_not_approved"


class RepositoryError(KairoError):
    code = "repository_error"


class AnalysisError(KairoError):
    code = "analysis_error"


class LLMNotConfiguredError(KairoError):
    code = "llm_not_configured"


class LLMResponseError(KairoError):
    code = "llm_response_error"


class TaskGenerationError(KairoError):
    code = "task_generation_error"


class ExecutionError(KairoError):
    code = "execution_error"


class EvidenceError(KairoError):
    code = "evidence_error"


class HarborError(KairoError):
    code = "harbor_error"


class StageNotImplementedError(KairoError):
    code = "stage_not_implemented"


class NotFoundError(KairoError):
    code = "not_found"
