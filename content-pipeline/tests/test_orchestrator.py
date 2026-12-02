from __future__ import annotations

from pathlib import Path

from content_agent.models import ContentBrief, RunStatus
from content_agent.orchestrator import Pipeline
from content_agent.stages.base import HumanApprovalStage
from content_agent.stages.research_stage import ResearchStage
from content_agent.stages.strategy_outline_stage import StrategyOutlineStage
from content_agent.stages.writer_stage import WriterStage


def make_brief() -> ContentBrief:
    return ContentBrief(
        topic="Flights Buenos Aires to Lima",
        target_keyword="vuelos buenos aires a lima",
        page_type="route_landing_page",
        target_country="Argentina",
        language="es",
        business_goal="calls and bookings",
    )


def make_pipeline(deps, tmp_path: Path) -> Pipeline:
    stages = [
        ResearchStage(),
        StrategyOutlineStage(),
        HumanApprovalStage("outline_approval", "Review outline before writing."),
        WriterStage(),
    ]
    return Pipeline(stages, deps, checkpoint_dir=tmp_path / "runs")


def test_full_run_pauses_for_approval_then_completes(deps_factory, tmp_path):
    deps = deps_factory()
    pipeline = make_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    assert state.status == RunStatus.AWAITING_APPROVAL
    assert state.research is not None
    assert state.outline is not None
    assert state.draft is None  # writer hasn't run yet

    state = pipeline.approve(state.run_id, notes="Looks good")
    assert state.status == RunStatus.COMPLETED
    assert state.draft is not None
    assert state.approvals["outline_approval"].decision == "approved"


def test_rejected_run_halts_and_cannot_resume(deps_factory, tmp_path):
    deps = deps_factory()
    pipeline = make_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.reject(state.run_id, notes="Wrong angle")
    assert state.status == RunStatus.REJECTED

    import pytest

    with pytest.raises(ValueError):
        pipeline.resume(state.run_id)


def test_failed_stage_resumes_without_rerunning_earlier_stages(deps_factory, tmp_path):
    # Fail on the 3rd LLM call: research (1) + outline (2) succeed, writer (3) fails.
    deps = deps_factory(fail_on_call=3)
    pipeline = make_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)  # advances into WriterStage, which fails
    assert state.status == RunStatus.FAILED
    assert state.history[-1].stage == "writer"
    calls_before_resume = deps.llm.call_count
    assert calls_before_resume == 3

    # Research and outline results must still be present -- they were not re-run.
    assert state.research is not None
    assert state.outline is not None

    # Resuming should retry only the failed stage (one more LLM call), not
    # research or outline again.
    state = pipeline.resume(state.run_id)
    assert state.status == RunStatus.COMPLETED
    assert deps.llm.call_count == calls_before_resume + 1
    assert state.draft is not None


def test_checkpoint_written_after_every_successful_stage(deps_factory, tmp_path):
    deps = deps_factory()
    pipeline = make_pipeline(deps, tmp_path)
    state = pipeline.start(make_brief())

    reloaded = pipeline.checkpoints.load(state.run_id)
    assert reloaded.status == RunStatus.AWAITING_APPROVAL
    assert reloaded.research is not None
    assert reloaded.outline is not None
    assert [h.stage for h in reloaded.history] == ["research", "strategy_outline"]
