import pytest

from kairo.config import Settings
from kairo.exceptions import ConfigError


def test_defaults_when_env_empty(monkeypatch):
    for k in ("KAIRO_ENV", "KAIRO_LOG_LEVEL", "KAIRO_COMMAND_TIMEOUT_SEC", "KAIRO_LLM_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    s = Settings.from_env()
    assert s.env == "development"
    assert s.command_timeout_sec == 600
    assert s.llm_api_key is None


def test_invalid_timeout_raises(monkeypatch):
    monkeypatch.setenv("KAIRO_COMMAND_TIMEOUT_SEC", "abc")
    with pytest.raises(ConfigError):
        Settings.from_env()


def test_api_key_not_in_repr(monkeypatch):
    monkeypatch.setenv("KAIRO_LLM_API_KEY", "super-secret-value")
    assert "super-secret-value" not in repr(Settings.from_env())
