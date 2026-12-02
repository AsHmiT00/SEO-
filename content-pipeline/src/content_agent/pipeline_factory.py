"""Assembles the concrete pipeline.

Where the approval gates live:
1. After StrategyOutlineStage – human reviews title/meta/structure before drafting.
2. After QAStage – final human review before publishing.

The complete pipeline now includes:
Research → Flight Schedule → Competitor Analysis → Strategy/Outline → [Gate 1] → Writer → FactCheck → Optimization → EEAT → ImagePrompts → InternalLinking/Schema → Humanizer → QA → [Gate 2]
"""

from __future__ import annotations

from pathlib import Path

from content_agent.config import Settings, get_settings
from content_agent.llm.factory import get_llm_provider
from content_agent.orchestrator import Pipeline
from content_agent.research.factory import get_search_adapter
from content_agent.stages.base import Dependencies, HumanApprovalStage
from content_agent.stages.competitor_analysis_stage import CompetitorAnalysisStage
from content_agent.stages.eeat_stage import EEATStage
from content_agent.stages.fact_check_stage import FactCheckStage
from content_agent.stages.flight_schedule_stage import FlightScheduleStage
from content_agent.stages.humanizer_stage import HumanizerStage
from content_agent.stages.image_prompt_stage import ImagePromptStage
from content_agent.stages.internal_linking_schema_stage import InternalLinkingSchemaStage
from content_agent.stages.optimization_stage import OptimizationStage
from content_agent.stages.qa_stage import QAStage
from content_agent.stages.research_stage import ResearchStage
from content_agent.stages.strategy_outline_stage import StrategyOutlineStage
from content_agent.stages.writer_stage import WriterStage


def build_pipeline(settings: Settings | None = None) -> Pipeline:
    settings = settings or get_settings()
    deps = Dependencies(
        llm=get_llm_provider(settings),
        search=get_search_adapter(settings),
        settings=settings,
    )
    stages = [
        # Phase 1: Research and Planning
        ResearchStage(),
        FlightScheduleStage(),
        CompetitorAnalysisStage(),
        StrategyOutlineStage(),

        # Gate 1: Human reviews outline before drafting
        HumanApprovalStage(
            name="outline_approval",
            description="Review chosen title, meta description, slug, and section "
            "structure before the draft is written.",
        ),

        # Phase 2: Content Creation and Enhancement
        WriterStage(),
        FactCheckStage(),
        OptimizationStage(),
        EEATStage(),

        # Phase 3: Enhancements (visuals, internal links, schema)
        ImagePromptStage(),
        InternalLinkingSchemaStage(),

        # Phase 4: Humanize and Final QA
        HumanizerStage(),      # NEW: makes content sound human-written
        QAStage(),             # Final quality assurance on humanized draft

        # Gate 2: Human approves final content before publishing
        HumanApprovalStage(
            name="publish_approval",
            description="Review the final, humanized, QA-passed article before publishing.",
        ),
    ]
    return Pipeline(stages, deps, checkpoint_dir=Path(settings.runs_dir))