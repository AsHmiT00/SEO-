from __future__ import annotations

import pytest

from content_agent.models import Draft, EEATReport, ContentBrief, RunState, ResearchBrief
from content_agent.stages.eeat_stage import EEATStage


def test_eeat_stage_success(deps_factory):
    deps = deps_factory()
    state = RunState(
        run_id="test",
        brief=ContentBrief(
            topic="Test",
            target_keyword="test",
            page_type="route_landing_page",
            target_country="AR",
            language="es",
        ),
        draft=Draft(
            title="Test title",
            meta_description="Test meta",
            body_markdown="# Test\n\nContent.",
            word_count=10,
        ),
        research=ResearchBrief(
            primary_keyword="test",
            secondary_keywords=[],
            search_intent="informational",
            competitor_summary="",
            degraded_mode=False,
        )
    )

    stage = EEATStage()
    new_state = stage.run(state, deps)

    assert new_state.eeat is not None
    assert isinstance(new_state.eeat, EEATReport)
    assert len(new_state.eeat.experience_signals) > 0
    assert "practical" in new_state.eeat.experience_signals[0].lower()

    # If the canned response includes a revised_draft, it should be applied
    if new_state.eeat.revised_draft:
        assert new_state.draft.body_markdown == new_state.eeat.revised_draft.body_markdown


def test_eeat_stage_requires_draft_and_research(deps_factory):
    stage = EEATStage()
    deps = deps_factory()
    state = RunState(
        run_id="test",
        brief=ContentBrief(topic="x", target_keyword="x", page_type="x", target_country="x"),
        # draft is missing
    )
    with pytest.raises(AssertionError, match="requires a draft"):
        stage.run(state, deps)