"""
Module: html_report.py

Purpose:
Production-grade HTML report generator.

Responsibilities:
- Load Jinja templates
- Build rendering context
- Copy report assets
- Render HTML
- Save reports
"""

from __future__ import annotations

import shutil
import threading

from pathlib import Path

from typing import Dict
from typing import Any

from loguru import logger

from jinja2 import (
    Environment,
    FileSystemLoader,
    select_autoescape,
)

from app.reports.audit_report import SEOAuditReport


class HTMLReportGenerator:
    """
    Production HTML Report Generator.
    """

    TEMPLATE_NAME = "report.html"

    # =====================================================

    def __init__(
        self,
        template_dir: str = "app/reports/templates",
        output_dir: str = "data/reports"
    ):

        logger.info(
            "Initializing HTML Report Generator..."
        )

        self.template_dir = Path(template_dir)

        self.output_dir = Path(output_dir)

        self.assets_dir = self.template_dir / "assets"

        self.output_assets = self.output_dir / "assets"

        # One HTMLReportGenerator instance is shared across a whole
        # batch (see ReportExporter/AuditService), and batch audits
        # run several sites concurrently via asyncio.to_thread. Every
        # call to generate() ends up copying the same static asset
        # files (script.js, style.css, ...) into the same
        # output_assets directory. Without this lock, two threads can
        # shutil.copy2() the same destination file at the same
        # instant -- this is silently racy on Linux/Mac and raises
        # PermissionError: [WinError 32] on Windows, which is exactly
        # what surfaces when running a multi-URL batch.
        self._assets_lock = threading.Lock()

        self.output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.environment = Environment(

            loader=FileSystemLoader(
                str(self.template_dir)
            ),

            autoescape=select_autoescape(
                ["html", "xml"]
            )

        )

    # =====================================================

    @property
    def template(self):

        logger.info(
            "Loading report template..."
        )

        return self.environment.get_template(
            self.TEMPLATE_NAME
        )

    # =====================================================

    def build_context(
        self,
        report: SEOAuditReport
    ) -> Dict[str, Any]:

        logger.info(
            "Building HTML context..."
        )

        return {

            "report": report,

            "url": report.url,

            "timestamp": report.timestamp,

            "version": report.version,

            "overall_score": report.overall_score,

            "overall_grade": report.overall_grade,

            "summary": report.summary,

            "statistics": report.statistics,

            "issues": report.issues,

            "recommendations": report.recommendations,

            "analyzer_results":
                report.analyzer_results,

            "analyzer_scores":
                report.analyzer_scores,

            "metadata":
                report.metadata,

            "health":
                report.metadata.get(
                    "health",
                    ""
                ),

            "category_scores":
                report.metadata.get(
                    "category_scores",
                    {}
                ),

            "top_issues":
                report.metadata.get(
                    "top_issues",
                    []
                ),

            "top_recommendations":
                report.metadata.get(
                    "top_recommendations",
                    []
                ),

            "executive_summary":
                report.metadata.get(
                    "executive_summary",
                    {}
                ),

            "score_summary":
                report.metadata.get(
                    "score_summary",
                    {}
                ),

            "analyzer_breakdown":
                report.metadata.get(
                    "analyzer_breakdown",
                    {}
                ),

            "ai_context":
                report.metadata.get(
                    "ai_context",
                    {}
                )

        }

    # =====================================================

    def validate_context(
        self,
        context: Dict[str, Any]
    ) -> None:

        required = [

            "url",

            "overall_score",

            "overall_grade",

            "summary",

            "statistics"

        ]

        for field in required:

            if field not in context:

                raise ValueError(

                    f"Missing context field: {field}"

                )

    # =====================================================

    def copy_assets(self):

        logger.info(
            "Copying assets..."
        )

        # Serialize: see the comment on self._assets_lock in __init__.
        with self._assets_lock:

            self.output_assets.mkdir(
                parents=True,
                exist_ok=True
            )

            if not self.assets_dir.exists():

                logger.warning(
                    "Assets directory not found."
                )

                return

            for asset in self.assets_dir.iterdir():

                if asset.is_file():

                    shutil.copy2(

                        asset,

                        self.output_assets / asset.name

                    )

        logger.success(
            "Assets copied."
        )
    
        # =====================================================

    def render(
        self,
        report: SEOAuditReport
    ) -> str:
        """
        Render the HTML report.
        """

        logger.info(
            "Rendering HTML..."
        )

        context = self.build_context(report)

        self.validate_context(context)

        html = self.template.render(**context)

        logger.success(
            "HTML rendered successfully."
        )

        return html

    # =====================================================

    def output_file(
        self,
        report: SEOAuditReport
    ) -> Path:
        """
        Compute the output HTML filename.
        """

        filename = (

            report.url

            .replace("https://", "")

            .replace("http://", "")

            .replace("/", "_")

        )

        return self.output_dir / f"{filename}.html"

    # =====================================================

    def save(
        self,
        report: SEOAuditReport,
        html: str
    ) -> Path:
        """
        Save the rendered HTML.
        """

        output = self.output_file(report)

        output.write_text(

            html,

            encoding="utf-8"

        )

        logger.success(

            f"Saved report: {output}"

        )

        return output

    # =====================================================

    def generate(
        self,
        report: SEOAuditReport
    ) -> Path:
        """
        Complete report generation pipeline.
        """

        logger.info(
            "Generating report..."
        )

        self.copy_assets()

        html = self.render(report)

        path = self.save(

            report,

            html

        )

        logger.success(
            "Report generation completed."
        )

        return path

    # =====================================================

    def preview(
        self,
        report: SEOAuditReport
    ) -> str:
        """
        Returns rendered HTML.
        """

        return self.render(report)

    # =====================================================

    def exists(
        self,
        report: SEOAuditReport
    ) -> bool:
        """
        Check if report exists.
        """

        return self.output_file(

            report

        ).exists()

    # =====================================================

    def delete(
        self,
        report: SEOAuditReport
    ) -> bool:
        """
        Delete generated report.
        """

        file = self.output_file(

            report

        )

        if not file.exists():

            return False

        file.unlink()

        logger.info(

            f"Deleted report: {file}"

        )

        return True