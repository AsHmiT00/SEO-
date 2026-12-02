"""
Module: context_builder.py

Builds an AI-friendly context from SEOAuditReport.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict

from loguru import logger

from app.reports.audit_report import SEOAuditReport


@dataclass
class AIContext:

    website: str

    title: str

    overall_score: float

    overall_grade: str

    health: str

    summary: Dict[str, Any]

    statistics: Dict[str, Any]

    analyzer_scores: Dict[str, Any]

    top_issues: Any

    top_recommendations: Any

    keywords: Any

    entities: Any

    intent: Any


class AIContextBuilder:

    """
    Converts SEOAuditReport into an LLM-ready context.
    """

    def build(

        self,

        report: SEOAuditReport

    ) -> AIContext:

        logger.info(

            "Building AI context..."

        )

        metadata = report.metadata

        context = AIContext(

            website=report.url,

            title=report.page.title,

            overall_score=report.overall_score,

            overall_grade=report.overall_grade,

            health=metadata.get(

                "health",

                ""

            ),

            summary=asdict(report.summary),

            statistics=asdict(report.statistics),

            analyzer_scores=report.analyzer_scores,

            top_issues=metadata.get(

                "top_issues",

                []

            ),

            top_recommendations=metadata.get(

                "top_recommendations",

                []

            ),

            keywords=metadata.get(

                "ai_context",

                {}

            ).get(

                "secondary_keywords",

                []

            ),

            entities=metadata.get(

                "ai_context",

                {}

            ).get(

                "entities",

                {}

            ),

            intent=metadata.get(

                "ai_context",

                {}

            ).get(

                "intent",

                {}

            )

        )

        logger.success(

            "AI context built."

        )

        return context

    def build_dict(

        self,

        report: SEOAuditReport

    ) -> Dict[str, Any]:

        return asdict(

            self.build(report)

        )