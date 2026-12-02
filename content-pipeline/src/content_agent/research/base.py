"""Interface for real-world search/SERP data.

The Research stage needs actual Google results and competitor pages -- an
LLM's training data is not a substitute for "what's ranking right now."
This module defines the contract; `NoOpSearchAdapter` below is the only
implementation until a real SERP API key is available.

To add a real provider (Serper, Tavily, SerpApi, DataForSEO, ...):
  1. Create `research/<provider>_adapter.py` implementing `SearchAdapter`.
  2. Wire it up in `research/factory.py` based on `settings.search_provider`.
No other file in the project needs to change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from content_agent.models import SearchResult


class SearchAdapter(ABC):
    @abstractmethod
    def search(self, query: str, num_results: int = 10) -> List[SearchResult]:
        """Return live search results for `query`. Must raise rather than
        silently return fabricated data if the underlying API call fails."""


class NoOpSearchAdapter(SearchAdapter):
    """Placeholder used until a real SERP API key is configured.

    Deliberately returns an empty result set rather than asking the LLM to
    invent plausible-looking search results -- fabricated "competitor data"
    is worse than none, because it looks credible while being wrong.
    The Research stage detects the empty list and marks its output
    `degraded_mode=True` so this never silently passes as real research.
    """

    def search(self, query: str, num_results: int = 10) -> List[SearchResult]:
        return []
