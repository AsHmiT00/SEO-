from __future__ import annotations

import httpx
from bs4 import BeautifulSoup
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from content_agent.models import CompetitorAnalysis, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are a senior SEO competitor analyst for TiquetesDeVuelos.com.
Given the raw text content of top-ranking competitor pages, you extract actionable
insights about their content strategy, structure, and gaps. Be specific and practical."""

_RETRYABLE_ERRORS = (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError, httpx.HTTPStatusError)


class CompetitorAnalysisStage(Stage):
    name = "competitor_analysis"

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    )
    def _fetch_page(self, url: str, timeout: float = 30.0) -> str:
        """Fetch full HTML content of a competitor page."""
        response = httpx.get(url, timeout=timeout, follow_redirects=True)
        response.raise_for_status()
        return response.text

    def _extract_text(self, html: str) -> str:
        """Extract clean text from HTML, removing scripts, styles, and navigation."""
        soup = BeautifulSoup(html, 'html.parser')
        # Remove script, style, nav, footer, header elements
        for element in soup(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
        # Prefer main/article/body
        main_content = soup.find('main') or soup.find('article') or soup.find('body')
        if main_content:
            text = main_content.get_text(separator='\n', strip=True)
        else:
            text = soup.get_text(separator='\n', strip=True)
        # Clean up excessive whitespace
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        return '\n'.join(lines)

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        # Fetch live search results (top 20)
        search_results = deps.search.search(state.brief.target_keyword, num_results=20)
        if not search_results:
            # No real search data – degrade gracefully
            logger.warning("No search results available for competitor analysis – running in degraded mode.")
            state.competitor_analysis = CompetitorAnalysis(
                differentiation_strategy="No competitor data available; rely on general best practices.",
                degraded_mode=True,
                notes="No live search results were returned."
            )
            return state

        # Fetch and extract content for top 5 competitors (limit to avoid token bloat)
        competitor_pages = []
        for result in search_results[:5]:
            try:
                html = self._fetch_page(result.url)
                text = self._extract_text(html)
                # Trim to first 5000 chars to stay within token limits
                competitor_pages.append({
                    'url': result.url,
                    'title': result.title,
                    'snippet': result.snippet,
                    'content': text[:5000]
                })
                logger.debug(f"Fetched competitor content from {result.url}")
            except Exception as e:
                logger.warning(f"Failed to fetch {result.url}: {e}")
                continue

        if not competitor_pages:
            # We have search results but couldn't fetch any pages – degrade
            logger.warning("Could not fetch any competitor pages – running in degraded mode.")
            state.competitor_analysis = CompetitorAnalysis(
                differentiation_strategy="Unable to fetch competitor pages; rely on general best practices.",
                degraded_mode=True,
                notes="All competitor page fetches failed."
            )
            return state

        # Build prompt for LLM analysis
        competitor_text = "\n\n".join([
            f"COMPETITOR: {p['title']}\nURL: {p['url']}\nContent excerpt:\n{p['content']}"
            for p in competitor_pages
        ])

        user_prompt = f"""Analyze these top-ranking competitor pages for the keyword "{state.brief.target_keyword}":

{competitor_text}

Provide:
1. Common patterns (what all competitors cover) – list as strings.
2. Unique selling points for each competitor – include the URL and a brief USP.
3. Content gaps (what's missing that we could cover) – list as strings.
4. Structural patterns (e.g., heading hierarchies, FAQ usage, use of lists) – list as strings.
5. Key entities mentioned (destinations, airlines, airports, etc.) – list as strings.
6. Recommended differentiation strategy for our page – a concise paragraph.
Return a single JSON object matching the CompetitorAnalysis schema."""

        analysis = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, CompetitorAnalysis)
        analysis.degraded_mode = False
        state.competitor_analysis = analysis
        return state