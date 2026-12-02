from __future__ import annotations

import pytest

from content_agent.models import Draft, HumanizedResult, ContentBrief, RunState
from content_agent.stages.humanizer_stage import HumanizerStage


def test_humanizer_stage_success(deps_factory):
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
            title="Test Title",
            meta_description="Test meta.",
            body_markdown="# Heading\n\nThis is a test article.",
            word_count=6,
        ),
    )

    stage = HumanizerStage()
    new_state = stage.run(state, deps)

    assert new_state.humanized is not None
    assert isinstance(new_state.humanized, HumanizedResult)
    assert new_state.humanized.changes_summary
    assert new_state.draft.body_markdown == new_state.humanized.revised_draft.body_markdown
    assert new_state.draft.word_count == new_state.humanized.revised_draft.word_count


def test_humanizer_stage_requires_draft(deps_factory):
    stage = HumanizerStage()
    deps = deps_factory()
    state = RunState(
        run_id="test",
        brief=ContentBrief(topic="x", target_keyword="x", page_type="x", target_country="x"),
        # draft missing
    )
    with pytest.raises(AssertionError, match="requires a draft"):
        stage.run(state, deps)