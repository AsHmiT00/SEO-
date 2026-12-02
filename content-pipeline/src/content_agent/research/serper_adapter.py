"""Serper.dev: cheap, fast Google SERP API returning structured JSON
(title/link/snippet) that maps directly onto our `SearchResult` model with
no transformation needed.

Auth: `X-API-KEY` header. One request = one query, returns up to
`num_results` organic results (Serper bills 1 credit for <=10 results, 2
credits for 11-100 -- default `num_results=10` in `ResearchStage` stays at
the cheaper rate).
"""

from __future__ import annotations

from typing import List

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from content_agent.models import SearchResult
from content_agent.research.base import SearchAdapter

_ENDPOINT = "https://google.serper.dev/search"

_RETRYABLE_ERRORS = (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError)


class SerperAdapter(SearchAdapter):
    def __init__(self, api_key: str, timeout: float = 15.0):
        self._api_key = api_key
        self._timeout = timeout

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    )
    def search(self, query: str, num_results: int = 10) -> List[SearchResult]:
        response = httpx.post(
            _ENDPOINT,
            headers={"X-API-KEY": self._api_key, "Content-Type": "application/json"},
            json={"q": query, "num": num_results},
            timeout=self._timeout,
        )
        # Deliberately raise rather than silently return [] on a real API
        # error -- an empty list means "no results", not "the call failed",
        # and ResearchStage treats an empty list as a signal to run in
        # degraded_mode. A failed call should surface as a failed stage
        # (checkpointed, resumable) instead of being mistaken for that.
        response.raise_for_status()
        payload = response.json()

        results: List[SearchResult] = []
        for item in payload.get("organic", [])[:num_results]:
            title = item.get("title")
            url = item.get("link")
            if not title or not url:
                continue
            results.append(SearchResult(title=title, url=url, snippet=item.get("snippet", "")))
        return results
