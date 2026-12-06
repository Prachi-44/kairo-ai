"""LLM access point. No provider adapter ships with the starter.

To add one, implement `complete()` and `model_name` (see interfaces.LLMClient), read the
key from Settings.llm_api_key, and return it from `build_llm_client`.
"""

from __future__ import annotations

from kairo.config import Settings
from kairo.exceptions import LLMNotConfiguredError


class NotConfiguredLLMClient:
    model_name = "unconfigured"

    def complete(self, system: str, prompt: str, *, max_tokens: int = 4096) -> str:
        raise LLMNotConfiguredError(
            "No LLM provider adapter is configured. Implement one in kairo/llm/client.py "
            "and set KAIRO_LLM_PROVIDER, KAIRO_LLM_MODEL and KAIRO_LLM_API_KEY."
        )


def build_llm_client(settings: Settings):
    # TODO(antigravity): return a real provider adapter when settings.llm_provider is set.
    return NotConfiguredLLMClient()
