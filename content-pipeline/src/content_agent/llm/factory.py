from __future__ import annotations

from content_agent.config import Settings
from content_agent.llm.base import LLMProvider


def get_llm_provider(settings: Settings) -> LLMProvider:
    """Build the configured LLM provider. This is the only place in the
    codebase that branches on `settings.llm_provider` -- every stage just
    depends on the `LLMProvider` interface, so adding a third provider later
    means editing this function and nothing else.
    """
    if settings.llm_provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError(
                "llm_provider is 'anthropic' but ANTHROPIC_API_KEY is not set. "
                "Add it to your .env file."
            )
        from content_agent.llm.anthropic_provider import AnthropicProvider

        return AnthropicProvider(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
            max_tokens=settings.llm_max_tokens,
            max_retries=settings.max_llm_retries,
        )

    if settings.llm_provider == "openai":
        if not settings.openai_api_key:
            raise ValueError(
                "llm_provider is 'openai' but OPENAI_API_KEY is not set. "
                "Add it to your .env file."
            )
        from content_agent.llm.openai_provider import OpenAIProvider

        return OpenAIProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            max_tokens=settings.llm_max_tokens,
            max_retries=settings.max_llm_retries,
        )

    if settings.llm_provider == "groq":
        if not settings.groq_api_key:
            raise ValueError(
                "llm_provider is 'groq' but GROQ_API_KEY is not set. "
                "Get a free key at https://console.groq.com and add it to your .env file."
            )
        from content_agent.llm.groq_provider import GroqProvider

        return GroqProvider(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            base_url=settings.groq_base_url,
            max_tokens=settings.llm_max_tokens,
            max_retries=settings.max_llm_retries,
        )

    if settings.llm_provider == "deepseek":
        if not settings.deepseek_api_key:
            raise ValueError(
                "llm_provider is 'deepseek' but DEEPSEEK_API_KEY is not set. "
                "Add it to your .env file."
            )
        from content_agent.llm.deepseek_provider import DeepSeekProvider

        return DeepSeekProvider(
            api_key=settings.deepseek_api_key,
            model=settings.deepseek_model,
            base_url=settings.deepseek_base_url,
            max_tokens=settings.llm_max_tokens,
            max_retries=settings.max_llm_retries,
        )

    if settings.llm_provider == "gemini":
        if not settings.gemini_api_key:
            raise ValueError(
                "llm_provider is 'gemini' but GEMINI_API_KEY is not set. "
                "Get a key at https://aistudio.google.com/apikey and add it to your .env file."
            )
        from content_agent.llm.gemini_provider import GeminiProvider

        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            base_url=settings.gemini_base_url,
            max_tokens=settings.llm_max_tokens,
            max_retries=settings.max_llm_retries,
        )

    raise ValueError(f"Unknown llm_provider: {settings.llm_provider!r}")