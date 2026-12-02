from __future__ import annotations

from pathlib import Path

import pytest

from content_agent.models import ContentBrief, RunStatus
from content_agent.orchestrator import Pipeline
from content_agent.stages.base import HumanApprovalStage
from content_agent.stages.fact_check_stage import FactCheckStage
from content_agent.stages.image_prompt_stage import ImagePromptStage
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
        ImagePromptStage(),
    ]
    return Pipeline(stages, deps, checkpoint_dir=tmp_path / "runs")


def test_image_prompt_stage_runs_after_optimization(deps_factory, tmp_path):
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
        "image_prompts",
    ]

    assert state.image_prompts is not None
    assert state.image_prompts.hero_image.placement == "hero"
    assert len(state.image_prompts.section_images) == 1
    assert state.image_prompts.section_images[0].placement == "Rutas y aerolineas disponibles"
    assert len(state.image_prompts.hero_image.alt_text) <= 125


def test_image_prompt_stage_reads_the_optimized_draft_not_the_raw_draft(deps_factory, tmp_path):
    # The optimization fixture's revised_draft body contains "directos"; the raw
    # writer draft doesn't. ImagePromptStage runs last, so by the time it's called
    # state.draft must already be the optimization stage's output, not an earlier
    # stage's, confirming stage ordering wasn't accidentally changed.
    deps = deps_factory()
    pipeline = make_full_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)

    assert "directos" in state.draft.body_markdown
    assert state.image_prompts is not None


def test_image_prompt_stage_failure_resumes_without_rerunning_optimization(deps_factory, tmp_path):
    # Calls: research(1), outline(2), writer(3), fact_check(4), optimization(5),
    # image_prompts(6) fails.
    deps = deps_factory(fail_on_call=6)
    pipeline = make_full_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)

    assert state.status == RunStatus.FAILED
    assert state.history[-1].stage == "image_prompts"
    assert state.optimization is not None  # optimization succeeded and was checkpointed
    calls_before_resume = deps.llm.call_count
    assert calls_before_resume == 6

    state = pipeline.resume(state.run_id)
    assert state.status == RunStatus.COMPLETED
    assert deps.llm.call_count == calls_before_resume + 1
    assert state.image_prompts is not None
