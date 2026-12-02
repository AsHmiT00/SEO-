from __future__ import annotations

import pytest

from content_agent.models import QAReport, Draft, ContentBrief, RunState, ResearchBrief
from content_agent.stages.qa_stage import QAStage


def test_qa_stage_success(deps_factory):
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

    stage = QAStage()
    new_state = stage.run(state, deps)

    assert new_state.qa is not None
    assert isinstance(new_state.qa, QAReport)
    assert new_state.qa.passed is True
    assert len(new_state.qa.issues_found) > 0
    assert new_state.draft.body_markdown == new_state.qa.revised_draft.body_markdown


def test_qa_stage_requires_draft_and_research(deps_factory):
    stage = QAStage()
    deps = deps_factory()
    state = RunState(
        run_id="test",
        brief=ContentBrief(topic="x", target_keyword="x", page_type="x", target_country="x"),
        # draft missing
    )
    with pytest.raises(AssertionError, match="requires a draft"):
        stage.run(state, deps)