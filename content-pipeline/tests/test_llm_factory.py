from __future__ import annotations

import pytest

from content_agent.config import Settings
from content_agent.llm.factory import get_llm_provider


def _settings(**overrides) -> Settings:
    base = dict(_env_file=None)
    base.update(overrides)
    return Settings(**base)


def test_groq_provider_selected_and_requires_api_key():
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        get_llm_provider(_settings(llm_provider="groq", groq_api_key=None))


def test_groq_provider_builds_with_key():
    provider = get_llm_provider(_settings(llm_provider="groq", groq_api_key="test-key"))
    from content_agent.llm.groq_provider import GroqProvider

    assert isinstance(provider, GroqProvider)


def test_deepseek_provider_selected_and_requires_api_key():
    with pytest.raises(ValueError, match="DEEPSEEK_API_KEY"):
        get_llm_provider(_settings(llm_provider="deepseek", deepseek_api_key=None))


def test_deepseek_provider_builds_with_key():
    provider = get_llm_provider(_settings(llm_provider="deepseek", deepseek_api_key="test-key"))
    from content_agent.llm.deepseek_provider import DeepSeekProvider

    assert isinstance(provider, DeepSeekProvider)


def test_anthropic_provider_requires_api_key():
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        get_llm_provider(_settings(llm_provider="anthropic", anthropic_api_key=None))


def test_openai_provider_requires_api_key():
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        get_llm_provider(_settings(llm_provider="openai", openai_api_key=None))


def test_unknown_provider_raises():
    with pytest.raises(ValueError):
        get_llm_provider(_settings(llm_provider="not-a-real-provider"))
