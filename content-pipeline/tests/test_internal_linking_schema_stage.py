from __future__ import annotations

from pathlib import Path

import pytest

from content_agent.models import ContentBrief, RunStatus
from content_agent.orchestrator import Pipeline
from content_agent.stages.base import HumanApprovalStage
from content_agent.stages.fact_check_stage import FactCheckStage
from content_agent.stages.image_prompt_stage import ImagePromptStage
from content_agent.stages.internal_linking_schema_stage import InternalLinkingSchemaStage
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
        InternalLinkingSchemaStage(),
    ]
    return Pipeline(stages, deps, checkpoint_dir=tmp_path / "runs")


def test_internal_linking_schema_stage_runs_last(deps_factory, tmp_path):
    deps = deps_factory()
    pipeline = make_full_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)

    assert state.status == RunStatus.COMPLETED
    assert state.history[-1].stage == "internal_linking_schema"

    assert state.internal_linking is not None
    assert state.internal_linking.degraded_mode is True
    assert len(state.internal_linking.suggestions) == 1

    assert state.schema_markup is not None
    assert "Article" in state.schema_markup.schema_types
    assert "jorge-chavez" in state.draft.body_markdown


def test_internal_linking_schema_stage_rejects_invalid_json(deps_factory, tmp_path):
    deps = deps_factory()
    # Corrupt the canned JSON-LD to confirm the stage fails loudly instead of
    # checkpointing broken schema markup.
    deps.llm.responses["InternalLinkingSchemaResult"]["schema_markup"]["json_ld"] = "{not valid json"
    pipeline = make_full_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)

    assert state.status == RunStatus.FAILED
    assert state.history[-1].stage == "internal_linking_schema"


def test_internal_linking_schema_stage_failure_resumes_without_rerunning_image_prompts(deps_factory, tmp_path):
    # Calls: research(1), outline(2), writer(3), fact_check(4), optimization(5),
    # image_prompts(6), internal_linking_schema(7) fails.
    deps = deps_factory(fail_on_call=7)
    pipeline = make_full_pipeline(deps, tmp_path)

    state = pipeline.start(make_brief())
    state = pipeline.approve(state.run_id)

    assert state.status == RunStatus.FAILED
    assert state.history[-1].stage == "internal_linking_schema"
    assert state.image_prompts is not None  # image_prompts succeeded and was checkpointed
    calls_before_resume = deps.llm.call_count
    assert calls_before_resume == 7

    state = pipeline.resume(state.run_id)
    assert state.status == RunStatus.COMPLETED
    assert deps.llm.call_count == calls_before_resume + 1
    assert state.schema_markup is not None