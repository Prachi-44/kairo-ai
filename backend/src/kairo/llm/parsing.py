"""Helpers for turning raw LLM text into validated data."""

from __future__ import annotations

import json
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from kairo.exceptions import LLMResponseError

T = TypeVar("T", bound=BaseModel)

_FENCE_RE = re.compile(r"```(?:json|diff|patch)?\s*\n(.*?)```", re.DOTALL)


def extract_json_text(raw: str) -> str:
    fenced = _FENCE_RE.search(raw)
    candidate = fenced.group(1) if fenced else raw
    start = min((i for i in (candidate.find("{"), candidate.find("[")) if i != -1), default=-1)
    if start == -1:
        raise LLMResponseError("No JSON found in LLM response")
    return candidate[start:].strip()


def parse_model(raw: str, model: type[T]) -> T:
    text = extract_json_text(raw)
    try:
        data, _ = json.JSONDecoder().raw_decode(text)
        return model.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise LLMResponseError(f"LLM response did not match {model.__name__}: {exc}") from exc


def parse_model_list(raw: str, model: type[T]) -> list[T]:
    text = extract_json_text(raw)
    try:
        data, _ = json.JSONDecoder().raw_decode(text)
        if not isinstance(data, list):
            raise LLMResponseError("Expected a JSON array")
        return [model.model_validate(item) for item in data]
    except (json.JSONDecodeError, ValidationError) as exc:
        raise LLMResponseError(f"LLM response did not match list[{model.__name__}]: {exc}") from exc


def extract_diff(raw: str) -> str:
    fenced = _FENCE_RE.search(raw)
    text = (fenced.group(1) if fenced else raw).strip("\n")
    idx = text.find("diff --git")
    if idx == -1:
        raise LLMResponseError("No 'diff --git' header found in LLM response")
    return text[idx:].rstrip("\n") + "\n"
