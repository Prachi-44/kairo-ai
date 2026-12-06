import json

import httpx
import pytest

from kairo.config import Settings
from kairo.exceptions import LLMNotConfiguredError, LLMResponseError
from kairo.llm.client import HttpLLMClient, NotConfiguredLLMClient, build_llm_client


def test_build_llm_client_unconfigured_reports_missing_vars(monkeypatch):
    for k in ("KAIRO_LLM_PROVIDER", "KAIRO_LLM_MODEL", "KAIRO_LLM_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    client = build_llm_client(Settings.from_env())
    assert isinstance(client, NotConfiguredLLMClient)
    with pytest.raises(LLMNotConfiguredError) as exc:
        client.complete("sys", "hi")
    msg = exc.value.message
    assert "KAIRO_LLM_PROVIDER" in msg
    assert "KAIRO_LLM_MODEL" in msg
    assert "KAIRO_LLM_API_KEY" in msg


def test_unsupported_provider_raises():
    with pytest.raises(LLMNotConfiguredError):
        HttpLLMClient(provider="unknown", model="m", api_key="k")


def test_gemini_client_parses_text_and_usage():
    seen_headers: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.update(dict(request.headers))
        assert "test-secret" not in str(request.url)
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}],
                "usageMetadata": {
                    "promptTokenCount": 12,
                    "candidatesTokenCount": 5,
                    "totalTokenCount": 17,
                },
            },
        )

    client = HttpLLMClient(
        provider="gemini",
        model="gemini-2.5-flash",
        api_key="test-secret",
        transport=httpx.MockTransport(handler),
    )
    out = client.complete("system", "prompt")
    assert out == '{"ok": true}'
    assert seen_headers.get("x-goog-api-key") == "test-secret"
    assert client.model_name == "gemini:gemini-2.5-flash"
    assert client.last_usage is not None
    assert client.last_usage.total_tokens == 17


def test_openai_and_anthropic_clients():
    def openai_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer k-openai"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "hello"}}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
            },
        )

    oa = HttpLLMClient(
        provider="openai",
        model="gpt-4o-mini",
        api_key="k-openai",
        transport=httpx.MockTransport(openai_handler),
    )
    assert oa.complete("sys", "hi") == "hello"
    assert oa.last_usage and oa.last_usage.total_tokens == 4

    def anth_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "k-anth"
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "world"}],
                "usage": {"input_tokens": 5, "output_tokens": 2},
            },
        )

    an = HttpLLMClient(
        provider="anthropic",
        model="claude-3-5-sonnet-latest",
        api_key="k-anth",
        transport=httpx.MockTransport(anth_handler),
    )
    assert an.complete("sys", "hi") == "world"
    assert an.last_usage and an.last_usage.total_tokens == 7


def test_retries_transient_503_then_succeeds():
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, text="busy")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = HttpLLMClient(
        provider="openai",
        model="gpt-4o-mini",
        api_key="k",
        max_retries=1,
        transport=httpx.MockTransport(handler),
    )
    assert client.complete("sys", "hi") == "ok"
    assert attempts == 2


def test_400_raises_llm_response_error():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text=json.dumps({"error": "bad request"}))

    client = HttpLLMClient(
        provider="openai",
        model="gpt-4o-mini",
        api_key="k",
        max_retries=0,
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(LLMResponseError):
        client.complete("sys", "hi")
