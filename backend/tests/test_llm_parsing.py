import pytest

from kairo.exceptions import LLMResponseError
from kairo.llm.parsing import extract_diff, parse_model, parse_model_list
from kairo.models import TaskDraft
from kairo.testgen.generator import assert_safe_relative


def test_parse_model_from_fenced_json():
    raw = 'Here:\n```json\n{"title":"t","instruction":"i","acceptance_criteria":["a"],' \
          '"target_files":["f.py"]}\n```'
    assert parse_model(raw, TaskDraft).title == "t"


def test_parse_model_rejects_wrong_shape():
    with pytest.raises(LLMResponseError):
        parse_model('{"title": 1}', TaskDraft)


def test_parse_list_requires_array():
    with pytest.raises(LLMResponseError):
        parse_model_list('{"a": 1}', TaskDraft)


def test_extract_diff_requires_header():
    with pytest.raises(LLMResponseError):
        extract_diff("no patch here")
    assert extract_diff("```diff\ndiff --git a/x b/x\n+1\n```").startswith("diff --git")


@pytest.mark.parametrize("bad", ["/abs.py", "../x.py", "a/../../x.py", "", "a\\b.py"])
def test_unsafe_test_paths_rejected(bad):
    with pytest.raises(LLMResponseError):
        assert_safe_relative(bad)
