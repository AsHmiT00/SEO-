from __future__ import annotations

from pathlib import Path

import pytest

from content_agent.models import ContentBrief, RunStatus
from content_agent.orchestrator import Pipeline
from content_agent.stages.base import HumanApprovalStage
from content_agent.stages.fact_check_stage import FactCheckStage
from content_agent.stages.optimization_stage import OptimizationStage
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


def make_full_pipeline(deps, tmp_path: Path) -> Pipeline:
    stages = [
        ResearchStage(),
        StrategyOutlineStage(),
        HumanApprovalStage("outline_approval", "Review outline before writing."),
        WriterStage(),
        FactCheckStage(),
        OptimizationStage(),
    ]
    return Pipeline(stages, deps, checkpoint_dir=tmp_path / "runs")


def test_full_pipeline_runs_fact_check_then_optimization(deps_factory, tmp_path):
    deps = deps_factory()
    pipeline = make_full_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)

    assert state.status == RunStatus.COMPLETED
    assert [h.stage for h in state.history] == [
        "research",
        "strategy_outline",
        "writer",
        "fact_check",
        "optimization",
    ]

    # Fact-check ran, flagged/fixed something, and left its report.
    assert state.fact_check is not None
    assert state.fact_check.passed is True
    assert len(state.fact_check.issues) == 1

    # Optimization ran after fact-check and produced its own report.
    assert state.optimization is not None
    assert len(state.optimization.geo_checks) == 1
    assert state.optimization.geo_checks[0].passed is False
    assert state.optimization.geo_checks[0].fix_applied is not None

    # The final draft is the optimization stage's revision, not the raw writer draft.
    assert "revisado" in state.draft.body_markdown or "directos" in state.draft.body_markdown
    assert state.draft.word_count == 10


def test_fact_check_marks_degraded_mode_from_research(deps_factory, tmp_path):
    deps = deps_factory()
    pipeline = make_full_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)

    # FakeSearchAdapter returns no results by default, so ResearchStage always
    # computes degraded_mode=True regardless of what the canned fixture says --
    # FactCheckStage must propagate that same signal, not just trust the LLM's
    # own (unreliable) opinion of whether it had live data.
    assert state.research.degraded_mode is True
    assert state.fact_check.degraded_mode is True


def test_optimization_stage_failure_resumes_without_rerunning_fact_check(deps_factory, tmp_path):
    # Calls: research(1), outline(2), writer(3), fact_check(4), optimization(5) fails.
    deps = deps_factory(fail_on_call=5)
    pipeline = make_full_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)

    assert state.status == RunStatus.FAILED
    assert state.history[-1].stage == "optimization"
    assert state.fact_check is not None  # fact_check succeeded and was checkpointed
    calls_before_resume = deps.llm.call_count
    assert calls_before_resume == 5

    state = pipeline.resume(state.run_id)
    assert state.status == RunStatus.COMPLETED
    assert deps.llm.call_count == calls_before_resume + 1
    assert state.optimization is not None
