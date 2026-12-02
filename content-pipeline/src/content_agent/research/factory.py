from __future__ import annotations

from loguru import logger

from content_agent.config import Settings
from content_agent.research.base import NoOpSearchAdapter, SearchAdapter


def get_search_adapter(settings: Settings) -> SearchAdapter:
    if not settings.search_provider or not settings.search_api_key:
        logger.warning(
            "No search_provider/search_api_key configured. Research stage will "
            "run in degraded mode (LLM knowledge only, no live SERP data). "
            "Set SEARCH_PROVIDER and SEARCH_API_KEY in .env once you have a key."
        )
        return NoOpSearchAdapter()

    if settings.search_provider == "serper":
        from content_agent.research.serper_adapter import SerperAdapter

        return SerperAdapter(api_key=settings.search_api_key)

    raise ValueError(
        f"Unknown search_provider: {settings.search_provider!r}. "
        "No adapter implemented for it yet."
    )
