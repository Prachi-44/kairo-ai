"""Provider-independent LLM client adapter.

Reads configuration strictly from Settings (environment variables):
- KAIRO_LLM_PROVIDER: gemini | openai | openai_compatible | anthropic
- KAIRO_LLM_MODEL: model identifier (e.g. gemini-2.5-flash, gpt-4o-mini, claude-3-5-sonnet-latest)
- KAIRO_LLM_API_KEY: provider secret (never logged, never passed to child tasks)
- KAIRO_LLM_BASE_URL: optional custom base URL (required for openai_compatible)
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import httpx

from kairo.config import Settings
from kairo.exceptions import LLMNotConfiguredError, LLMResponseError

logger = logging.getLogger(__name__)

SUPPORTED_PROVIDERS = ("gemini", "google", "openai", "openai_compatible", "anthropic")
_RETRYABLE_STATUSES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class LLMUsage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    latency_ms: int | None = None


def setup_guide(missing: list[str] | None = None) -> str:
    missing_part = f" Missing: {', '.join(missing)}." if missing else ""
    return (
        f"LLM provider is not configured.{missing_part} "
        "Set KAIRO_LLM_PROVIDER (one of: gemini, openai, openai_compatible, anthropic), "
        "KAIRO_LLM_MODEL, and KAIRO_LLM_API_KEY in the process environment."
    )


class NotConfiguredLLMClient:
    def __init__(self, message: str | None = None) -> None:
        self._message = message or setup_guide()
        self.last_usage: LLMUsage | None = None

    @property
    def model_name(self) -> str:
        return "unconfigured"

    def complete(self, system: str, prompt: str, *, max_tokens: int = 4096) -> str:
        raise LLMNotConfiguredError(self._message)


class HttpLLMClient:
    """Provider-independent HTTP LLM client with retries, timeouts, and usage tracking."""

    def __init__(
        self,
        *,
        provider: str,
        model: str,
        api_key: str,
        base_url: str | None = None,
        timeout_sec: int = 120,
        max_retries: int = 2,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        normalized = provider.strip().lower()
        if normalized not in SUPPORTED_PROVIDERS:
            raise LLMNotConfiguredError(
                f"Unsupported KAIRO_LLM_PROVIDER={provider!r}. "
                f"Supported: {', '.join(SUPPORTED_PROVIDERS)}."
            )
        if normalized == "openai_compatible" and not base_url:
            raise LLMNotConfiguredError(
                "KAIRO_LLM_BASE_URL must be set when KAIRO_LLM_PROVIDER=openai_compatible."
            )
        self._provider = "gemini" if normalized == "google" else normalized
        self._model = model.strip()
        self._api_key = api_key
        self._base_url = base_url.rstrip("/") if base_url else None
        self._timeout = timeout_sec
        self._max_retries = max_retries
        self._transport = transport
        self.last_usage: LLMUsage | None = None

    @property
    def model_name(self) -> str:
        return f"{self._provider}:{self._model}"

    def complete(self, system: str, prompt: str, *, max_tokens: int = 4096) -> str:
        url, headers, payload = self._build_request(system, prompt, max_tokens=max_tokens)
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            t0 = time.monotonic()
            try:
                with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                    resp = client.post(url, headers=headers, json=payload)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                logger.warning(
                    "LLM transport error (%s) attempt %d/%d",
                    type(exc).__name__,
                    attempt + 1,
                    self._max_retries + 1,
                )
                if attempt < self._max_retries:
                    time.sleep(min(2.0 * (2**attempt), 8.0))
                    continue
                raise LLMResponseError(f"LLM request failed after retries: {exc}") from exc

            latency_ms = int((time.monotonic() - t0) * 1000)
            if resp.status_code in _RETRYABLE_STATUSES and attempt < self._max_retries:
                logger.warning(
                    "LLM HTTP %s on attempt %d/%d; retrying",
                    resp.status_code,
                    attempt + 1,
                    self._max_retries + 1,
                )
                time.sleep(min(2.0 * (2**attempt), 8.0))
                continue
            if resp.status_code >= 400:
                detail = resp.text[:400].strip()
                raise LLMResponseError(f"LLM HTTP {resp.status_code}: {detail}")
            try:
                data = resp.json()
            except ValueError as exc:
                raise LLMResponseError(f"LLM returned invalid JSON body: {exc}") from exc
            text, usage = self._parse_response(data, latency_ms=latency_ms)
            self.last_usage = usage
            return text

        raise LLMResponseError(f"LLM request failed: {last_exc}")

    def _build_request(
        self, system: str, prompt: str, *, max_tokens: int
    ) -> tuple[str, dict[str, str], dict[str, object]]:
        if self._provider == "gemini":
            base = self._base_url or "https://generativelanguage.googleapis.com/v1beta"
            url = f"{base}/models/{self._model}:generateContent"
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": self._api_key,
            }
            payload: dict[str, object] = {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2},
            }
            return url, headers, payload

        if self._provider == "anthropic":
            base = self._base_url or "https://api.anthropic.com/v1"
            url = f"{base}/messages"
            headers = {
                "Content-Type": "application/json",
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
            }
            payload = {
                "model": self._model,
                "system": system,
                "max_tokens": max_tokens,
                "temperature": 0.2,
                "messages": [{"role": "user", "content": prompt}],
            }
            return url, headers, payload

        base = self._base_url or "https://api.openai.com/v1"
        url = f"{base}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        payload = {
            "model": self._model,
            "max_tokens": max_tokens,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        return url, headers, payload

    def _parse_response(self, data: dict[str, object], *, latency_ms: int) -> tuple[str, LLMUsage]:
        if self._provider == "gemini":
            candidates = data.get("candidates")
            if not isinstance(candidates, list) or not candidates:
                raise LLMResponseError(f"Gemini response missing candidates: {data}")
            content = candidates[0].get("content", {}) if isinstance(candidates[0], dict) else {}
            parts = content.get("parts", []) if isinstance(content, dict) else []
            text = "".join(
                p.get("text", "") for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str)
            ).strip()
            if not text:
                raise LLMResponseError("Gemini response contained empty text")
            meta = data.get("usageMetadata") if isinstance(data.get("usageMetadata"), dict) else {}
            usage = LLMUsage(
                prompt_tokens=_opt_int(meta.get("promptTokenCount")),
                completion_tokens=_opt_int(meta.get("candidatesTokenCount")),
                total_tokens=_opt_int(meta.get("totalTokenCount")),
                latency_ms=latency_ms,
            )
            return text, usage

        if self._provider == "anthropic":
            blocks = data.get("content")
            if not isinstance(blocks, list) or not blocks:
                raise LLMResponseError(f"Anthropic response missing content: {data}")
            text = "".join(
                b.get("text", "")
                for b in blocks
                if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
            ).strip()
            if not text:
                raise LLMResponseError("Anthropic response contained empty text")
            u = data.get("usage") if isinstance(data.get("usage"), dict) else {}
            inp = _opt_int(u.get("input_tokens"))
            out = _opt_int(u.get("output_tokens"))
            tot = (inp + out) if (inp is not None and out is not None) else None
            return text, LLMUsage(inp, out, tot, latency_ms)

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMResponseError(f"OpenAI response missing choices: {data}")
        msg = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
        text = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise LLMResponseError("OpenAI response contained empty content")
        u = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        return text.strip(), LLMUsage(
            prompt_tokens=_opt_int(u.get("prompt_tokens")),
            completion_tokens=_opt_int(u.get("completion_tokens")),
            total_tokens=_opt_int(u.get("total_tokens")),
            latency_ms=latency_ms,
        )


def _opt_int(val: object) -> int | None:
    return val if isinstance(val, int) else None


def build_llm_client(settings: Settings) -> NotConfiguredLLMClient | HttpLLMClient:
    missing: list[str] = []
    if not settings.llm_provider:
        missing.append("KAIRO_LLM_PROVIDER")
    if not settings.llm_model:
        missing.append("KAIRO_LLM_MODEL")
    if not settings.llm_api_key:
        missing.append("KAIRO_LLM_API_KEY")
    if missing:
        return NotConfiguredLLMClient(setup_guide(missing))
    return HttpLLMClient(
        provider=settings.llm_provider,  # type: ignore[arg-type]
        model=settings.llm_model,  # type: ignore[arg-type]
        api_key=settings.llm_api_key,  # type: ignore[arg-type]
        base_url=settings.llm_base_url,
        timeout_sec=settings.llm_timeout_sec,
        max_retries=settings.llm_max_retries,
    )
