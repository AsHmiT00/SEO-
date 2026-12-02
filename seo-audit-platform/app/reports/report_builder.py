"""
Module: report_builder.py

Purpose:
Build a production-grade SEOAuditReport from analyzer results.

Responsibilities:
- Validate analyzer output
- Calculate report metrics
- Aggregate analyzer results
- Generate report summary
- Prepare AI-ready metadata
"""

from __future__ import annotations

from collections import defaultdict
from statistics import mean
from typing import Dict, List, Any

from loguru import logger

from app.utils.models import (
    ParsedPage,
    AnalyzerResult,
)

from app.reports.audit_report import (
    SEOAuditReport,
    ReportSummary,
    ReportStatistics,
)


class ReportBuilder:
    """
    Production Report Builder.

    Every analyzer returns AnalyzerResult.

    This class merges every AnalyzerResult into one
    SEOAuditReport.
    """

    VERSION = "1.0"

    # =========================================================

    def __init__(self):

        logger.info("Initializing ReportBuilder")

    # =========================================================
    # Validation
    # =========================================================

    def validate_page(
        self,
        page: ParsedPage
    ) -> None:

        if page is None:

            raise ValueError(
                "ParsedPage cannot be None."
            )

        if not page.url:

            raise ValueError(
                "ParsedPage.url is empty."
            )

    # =========================================================

    def validate_results(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> None:

        if not analyzer_results:

            raise ValueError(
                "No analyzer results supplied."
            )

        for name, result in analyzer_results.items():

            if not isinstance(
                result,
                AnalyzerResult
            ):

                raise TypeError(

                    f"{name} is not AnalyzerResult."

                )

    # =========================================================
    # Generic Helpers
    # =========================================================

    def safe_mean(
        self,
        values: List[float]
    ) -> float:

        if not values:

            return 0.0

        return round(

            mean(values),

            2

        )

    # =========================================================

    def flatten_lists(
        self,
        values: List[List[Any]]
    ) -> List[Any]:

        output = []

        for item in values:

            output.extend(item)

        return output

    # =========================================================

    def unique(
        self,
        values: List[Any]
    ) -> List[Any]:

        seen = set()

        output = []

        for value in values:

            if value not in seen:

                seen.add(value)

                output.append(value)

        return output

    # =========================================================

    def analyzer_names(
        self,
        analyzer_results
    ):

        return list(

            analyzer_results.keys()

        )

    # =========================================================

    def analyzer_scores(
        self,
        analyzer_results
    ):

        return {

            name: result.score

            for name, result

            in analyzer_results.items()

        }

    # =========================================================

    def analyzer_statuses(
        self,
        analyzer_results
    ):

        return {

            name: result.status

            for name, result

            in analyzer_results.items()

        }

    # =========================================================

    def analyzer_count(
        self,
        analyzer_results
    ) -> int:

        return len(

            analyzer_results

        )

        # =========================================================
    # Score Engine
    # =========================================================

    # Relative importance of each analyzer in the overall health score.
    # Mirrors how real SEO audit tools weight foundational, high-impact
    # ranking factors (title/meta/content) above secondary signals.
    ANALYZER_WEIGHTS = {

        "title": 0.20,

        "meta": 0.20,

        "content": 0.20,

        "heading": 0.10,

        "keyword": 0.10,

        "link": 0.08,

        "image": 0.07,

        "schema": 0.05,

    }

    # Below this per-analyzer score, the issue is considered severe
    # enough (e.g. noindex, missing title) that it should visibly drag
    # down the overall score rather than be smoothed out by an average.
    CRITICAL_SCORE_THRESHOLD = 40

    def calculate_overall_score(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> float:

        if not analyzer_results:
            return 0.0

        weighted_total = 0.0
        weight_sum = 0.0
        critical_scores = []

        for name, result in analyzer_results.items():

            weight = self.ANALYZER_WEIGHTS.get(name, 0.05)

            weighted_total += result.score * weight
            weight_sum += weight

            if result.score < self.CRITICAL_SCORE_THRESHOLD:
                critical_scores.append(result.score)

        weighted_score = (
            weighted_total / weight_sum if weight_sum else 0.0
        )

        # If any analyzer reports a critical failure, pull the overall
        # score toward the worst offender so a single averaged-out good
        # analyzer can't mask a broken one (e.g. noindex, missing title).
        if critical_scores:

            worst = min(critical_scores)

            weighted_score = min(weighted_score, (weighted_score + worst) / 2)

        return round(weighted_score, 2)

    # =========================================================

    def calculate_grade(
        self,
        score: float
    ) -> str:

        if score >= 97:
            return "A+"

        elif score >= 90:
            return "A"

        elif score >= 80:
            return "B"

        elif score >= 70:
            return "C"

        elif score >= 60:
            return "D"

        return "F"

    # =========================================================

    def calculate_health(
        self,
        score: float
    ) -> str:

        if score >= 95:
            return "Excellent"

        elif score >= 85:
            return "Good"

        elif score >= 70:
            return "Average"

        elif score >= 50:
            return "Poor"

        return "Critical"

    # =========================================================

    def score_breakdown(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> Dict[str, float]:

        return {

            analyzer: result.score

            for analyzer, result

            in analyzer_results.items()

        }

    # =========================================================

    def average_score(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> float:

        return self.calculate_overall_score(

            analyzer_results

        )

    # =========================================================

    def lowest_scoring_analyzer(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ):

        return min(

            analyzer_results.items(),

            key=lambda x: x[1].score

        )

    # =========================================================

    def highest_scoring_analyzer(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ):

        return max(

            analyzer_results.items(),

            key=lambda x: x[1].score

        )

    # =========================================================

    def score_distribution(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ):

        distribution = {

            "excellent": 0,

            "good": 0,

            "average": 0,

            "poor": 0

        }

        for result in analyzer_results.values():

            if result.score >= 90:

                distribution["excellent"] += 1

            elif result.score >= 75:

                distribution["good"] += 1

            elif result.score >= 60:

                distribution["average"] += 1

            else:

                distribution["poor"] += 1

        return distribution

    # =========================================================

    def build_score_summary(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ):

        overall = self.calculate_overall_score(

            analyzer_results

        )

        return {

            "overall_score": overall,

            "grade": self.calculate_grade(

                overall

            ),

            "health": self.calculate_health(

                overall

            ),

            "highest":

                self.highest_scoring_analyzer(

                    analyzer_results

                )[0],

            "lowest":

                self.lowest_scoring_analyzer(

                    analyzer_results

                )[0],

            "distribution":

                self.score_distribution(

                    analyzer_results

                )

        }
    
        # =========================================================
    # Aggregation Engine
    # =========================================================

    def collect_issues(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> List[dict]:

        issues = []

        for analyzer_name, result in analyzer_results.items():

            for issue in result.issues:

                issues.append({

                    "analyzer": analyzer_name,

                    "issue": issue,

                    "severity": self.issue_severity(result.score)

                })

        return issues

    # =========================================================

    def collect_recommendations(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> List[dict]:

        recommendations = []

        for analyzer_name, result in analyzer_results.items():

            for recommendation in result.recommendations:

                recommendations.append({

                    "analyzer": analyzer_name,

                    "recommendation": recommendation

                })

        return recommendations

    # =========================================================

    def issue_severity(
        self,
        analyzer_score: float
    ) -> str:

        if analyzer_score >= 90:
            return "Low"

        elif analyzer_score >= 75:
            return "Medium"

        elif analyzer_score >= 60:
            return "High"

        return "Critical"

    # =========================================================

    def build_summary(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> ReportSummary:

        summary = ReportSummary()

        summary.total_analyzers = len(analyzer_results)

        for result in analyzer_results.values():

            status = result.status.lower()

            if status == "good":

                summary.passed += 1

            elif status == "average":

                summary.warning += 1

            else:

                summary.failed += 1

            summary.total_issues += len(result.issues)

            summary.total_recommendations += len(

                result.recommendations

            )

        return summary

    # =========================================================

    def build_statistics(
        self,
        page: ParsedPage
    ) -> ReportStatistics:

        return ReportStatistics(

            word_count=page.word_count,

            paragraph_count=page.paragraph_count,

            image_count=len(page.images),

            internal_links=len(page.internal_links),

            external_links=len(page.external_links),

            table_count=page.table_count,

            list_count=page.list_count,

            button_count=page.button_count,

            form_count=page.form_count

        )

    # =========================================================

    def build_metadata(
        self,
        page: ParsedPage
    ) -> Dict[str, Any]:

        return {

            "url": page.url,

            "title": page.title,

            "language": page.language,

            "canonical": page.canonical,

            "meta_description": page.meta_description,

            "timestamp": page.timestamp,

            "word_count": page.word_count

        }

    # =========================================================

    def analyzer_breakdown(
        self,
        analyzer_results: Dict[str, AnalyzerResult]
    ):

        breakdown = {}

        for name, result in analyzer_results.items():

            breakdown[name] = {

                "score": result.score,

                "status": result.status,

                "issues": len(result.issues),

                "recommendations": len(

                    result.recommendations

                )

            }

        return breakdown

        # =========================================================
    # AI Context Builder
    # =========================================================

    def build_ai_context(
        self,
        page: ParsedPage,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> Dict[str, Any]:

        keyword_details = {}

        if "keyword" in analyzer_results:

            keyword_details = analyzer_results[
                "keyword"
            ].details

        return {

            "url": page.url,

            "title": page.title,

            "meta_description": page.meta_description,

            "word_count": page.word_count,

            "language": page.language,

            "primary_keyword":
                keyword_details.get(
                    "primary_keyword"
                ),

            "secondary_keywords":
                keyword_details.get(
                    "secondary_keywords",
                    []
                ),

            "topics":
                keyword_details.get(
                    "topics",
                    []
                ),

            "entities":
                keyword_details.get(
                    "entities",
                    {}
                ),

            "intent":
                keyword_details.get(
                    "search_intent",
                    {}
                )

        }

    # =========================================================
    # Executive Summary
    # =========================================================

    def executive_summary(
        self,
        report
    ) -> Dict[str, Any]:

        return {

            "overall_score":
                report.overall_score,

            "grade":
                report.overall_grade,

            "health":
                self.calculate_health(
                    report.overall_score
                ),

            "issues":
                len(report.issues),

            "recommendations":
                len(report.recommendations)

        }

    # =========================================================

    def top_issues(
        self,
        issues,
        limit=10
    ):

        priority = {

            "Critical": 4,

            "High": 3,

            "Medium": 2,

            "Low": 1

        }

        issues = sorted(

            issues,

            key=lambda x:

            priority.get(

                x["severity"],

                0

            ),

            reverse=True

        )

        return issues[:limit]

    # =========================================================

    def top_recommendations(
        self,
        recommendations,
        limit=10
    ):

        return recommendations[:limit]

    # =========================================================
    # Category Scores
    # =========================================================

    def category_scores(
        self,
        analyzer_results
    ):

        categories = {

            "Content": [

                "content",

                "keyword",

                "heading"

            ],

            "Metadata": [

                "title",

                "meta"

            ],

            "Technical": [

                "schema",

                "link"

            ],

            "Media": [

                "image"

            ]

        }

        scores = {}

        for category, analyzers in categories.items():

            values = []

            for analyzer in analyzers:

                if analyzer in analyzer_results:

                    values.append(

                        analyzer_results[
                            analyzer
                        ].score

                    )

            scores[category] = self.safe_mean(values)

        return scores

    # =========================================================
    # Final Builder
    # =========================================================

    def build(
        self,
        page: ParsedPage,
        analyzer_results: Dict[str, AnalyzerResult]
    ) -> SEOAuditReport:

        logger.info(

            "Building SEO Audit Report"

        )

        self.validate_page(page)

        self.validate_results(

            analyzer_results

        )

        overall_score = self.calculate_overall_score(

            analyzer_results

        )

        report = SEOAuditReport(

            url=page.url,

            timestamp=page.timestamp,

            version=self.VERSION,

            page=page,

            overall_score=overall_score,

            overall_grade=self.calculate_grade(

                overall_score

            ),

            analyzer_results=analyzer_results,

            analyzer_scores=self.analyzer_scores(

                analyzer_results

            ),

            issues=self.collect_issues(

                analyzer_results

            ),

            recommendations=self.collect_recommendations(

                analyzer_results

            ),

            summary=self.build_summary(

                analyzer_results

            ),

            statistics=self.build_statistics(

                page

            ),

            metadata=self.build_metadata(

                page

            )

        )

        report.metadata.update({

            "health":

                self.calculate_health(

                    overall_score

                ),

            "score_summary":

                self.build_score_summary(

                    analyzer_results

                ),

            "category_scores":

                self.category_scores(

                    analyzer_results

                ),

            "analyzer_breakdown":

                self.analyzer_breakdown(

                    analyzer_results

                ),

            "executive_summary":

                self.executive_summary(

                    report

                ),

            "top_issues":

                self.top_issues(

                    report.issues

                ),

            "top_recommendations":

                self.top_recommendations(

                    report.recommendations

                ),

            "ai_context":

                self.build_ai_context(

                    page,

                    analyzer_results

                )

        })

        logger.success(

            "SEO Audit Report Built Successfully"

        )

        return report