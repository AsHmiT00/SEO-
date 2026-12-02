from __future__ import annotations

import pytest
from content_agent.models import CompetitorAnalysis, ContentBrief, RunState, SearchResult
from content_agent.stages.competitor_analysis_stage import CompetitorAnalysisStage
from content_agent.stages.base import Dependencies
from content_agent.llm.base import LLMProvider


# A custom search adapter that returns a few mock results to trigger the fetch flow
class MockSearchAdapter:
    def search(self, query: str, num_results: int = 10):
        return [
            SearchResult(
                title="Competitor A",
                url="https://example.com/a",
                snippet="Best flights",
            ),
            SearchResult(
                title="Competitor B",
                url="https://example.com/b",
                snippet="Cheap tickets",
            ),
        ]


def test_competitor_analysis_stage_success(deps_factory, canned_responses):
    # Override the search adapter in deps to return results
    deps = deps_factory()
    deps.search = MockSearchAdapter()

    # Patch the _fetch_page method to avoid real HTTP calls
    stage = CompetitorAnalysisStage()
    original_fetch = stage._fetch_page
    stage._fetch_page = lambda url, timeout=30: f"<html><body><h1>Title</h1><p>Content for {url}</p></body></html>"

    state = RunState(
        run_id="test",
        brief=ContentBrief(
            topic="Flights Buenos Aires to Lima",
            target_keyword="vuelos Buenos Aires Lima",
            page_type="route_landing_page",
            target_country="Argentina",
            language="es",
        )
    )

    new_state = stage.run(state, deps)

    # Restore original method (not strictly necessary)
    stage._fetch_page = original_fetch

    assert new_state.competitor_analysis is not None
    assert isinstance(new_state.competitor_analysis, CompetitorAnalysis)
    assert new_state.competitor_analysis.degraded_mode is False
    assert "common_patterns" in new_state.competitor_analysis.model_dump()
    assert len(new_state.competitor_analysis.common_patterns) > 0


def test_competitor_analysis_stage_degraded_mode_when_no_search_results(deps_factory):
    deps = deps_factory()
    # By default FakeSearchAdapter returns an empty list → degraded mode
    stage = CompetitorAnalysisStage()
    state = RunState(
        run_id="test",
        brief=ContentBrief(
            topic="Flights",
            target_keyword="test",
            page_type="route_landing_page",
            target_country="AR",
            language="es",
        )
    )
    new_state = stage.run(state, deps)
    assert new_state.competitor_analysis is not None
    assert new_state.competitor_analysis.degraded_mode is True
    assert new_state.competitor_analysis.differentiation_strategy.startswith("No competitor data available")