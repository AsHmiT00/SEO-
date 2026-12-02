"""
Module: audit_report.py

Purpose:
Defines the central SEO Audit Report model.

This object is the single source of truth for:
- HTML Report
- PDF Report
- Database
- AI Recommendation Engine
- Competitor Comparison
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any

from app.utils.models import ParsedPage, AnalyzerResult


# ==========================================================
# Overall Report Summary
# ==========================================================

@dataclass
class ReportSummary:

    total_analyzers: int = 0

    passed: int = 0

    warning: int = 0

    failed: int = 0

    total_issues: int = 0

    total_recommendations: int = 0


# ==========================================================
# Page Statistics
# ==========================================================

@dataclass
class ReportStatistics:

    word_count: int = 0

    paragraph_count: int = 0

    image_count: int = 0

    internal_links: int = 0

    external_links: int = 0

    table_count: int = 0

    list_count: int = 0

    button_count: int = 0

    form_count: int = 0


# ==========================================================
# SEO Audit Report
# ==========================================================

@dataclass
class SEOAuditReport:

    # ---------------------------------------------
    # Basic Information
    # ---------------------------------------------

    url: str

    timestamp: str

    version: str = "1.0"

    # ---------------------------------------------
    # Parsed Page
    # ---------------------------------------------

    page: ParsedPage = None

    # ---------------------------------------------
    # Scores
    # ---------------------------------------------

    overall_score: float = 0.0

    overall_grade: str = "F"

    # ---------------------------------------------
    # Analyzer Results
    # ---------------------------------------------

    analyzer_results: Dict[str, AnalyzerResult] = field(
        default_factory=dict
    )

    analyzer_scores: Dict[str, float] = field(
        default_factory=dict
    )

    # ---------------------------------------------
    # Aggregated Information
    # ---------------------------------------------

    issues: List[str] = field(
        default_factory=list
    )

    recommendations: List[str] = field(
        default_factory=list
    )

    summary: ReportSummary = field(
        default_factory=ReportSummary
    )

    statistics: ReportStatistics = field(
        default_factory=ReportStatistics
    )

    # ---------------------------------------------
    # AI Ready Data
    # ---------------------------------------------

    metadata: Dict[str, Any] = field(
        default_factory=dict
    )

    ai_insights: Dict[str, Any] = field(
        default_factory=dict
    )

    competitor_comparison: Dict[str, Any] = field(
        default_factory=dict
    )