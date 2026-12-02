from __future__ import annotations

import pytest
from pydantic import BaseModel

from content_agent.llm.base import LLMProvider, _extract_json


class Dummy(BaseModel):
    name: str
    count: int


class ScriptedProvider(LLMProvider):
    """Returns a fixed sequence of raw text responses, in order."""

    def __init__(self, responses: list[str], max_retries: int = 3):
        super().__init__(max_retries=max_retries)
        self._responses = list(responses)
        self._index = 0

    def _complete(self, system: str, user: str) -> str:
        response = self._responses[self._index]
        self._index += 1
        return response


def test_extract_json_handles_fenced_code_block():
    raw = 'Here you go:\n```json\n{"name": "a", "count": 1}\n```\nHope that helps.'
    assert _extract_json(raw) == '{"name": "a", "count": 1}'


def test_extract_json_handles_plain_object():
    raw = '{"name": "a", "count": 1}'
    assert _extract_json(raw) == raw


def test_extract_json_handles_surrounding_prose():
    raw = 'Sure, here is the JSON: {"name": "a", "count": 1} -- let me know if you need changes.'
    assert _extract_json(raw) == '{"name": "a", "count": 1}'


def test_generate_structured_succeeds_first_try():
    provider = ScriptedProvider(['{"name": "a", "count": 1}'])
    result = provider.generate_structured("system", "user", Dummy)
    assert result == Dummy(name="a", count=1)


def test_generate_structured_retries_after_invalid_json_then_succeeds():
    provider = ScriptedProvider(
        [
            '{"name": "a"}',  # missing required field -> validation error
            '{"name": "a", "count": 2}',  # corrected
        ],
        max_retries=3,
    )
    result = provider.generate_structured("system", "user", Dummy)
    assert result == Dummy(name="a", count=2)


def test_generate_structured_raises_after_exhausting_retries():
    provider = ScriptedProvider(['not json at all'] * 3, max_retries=3)
    with pytest.raises(RuntimeError):
        provider.generate_structured("system", "user", Dummy)
