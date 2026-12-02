"""
Module: exporter.py

Purpose:
Exports an SEOAuditReport into every supported format.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from loguru import logger

from app.reports.audit_report import SEOAuditReport
from app.reports.html_report import HTMLReportGenerator
from app.reports.pdf_report import PDFReportGenerator
from app.reports.json_report import JSONReportGenerator
from app.storage.sqlite_storage import SQLiteStorage


# ==========================================================
# Export Result
# ==========================================================

@dataclass
class ExportResult:

    success: bool = True

    html_path: str = ""

    pdf_path: str = ""

    json_path: str = ""

    audit_id: int = 0

    errors: List[str] = field(default_factory=list)


# ==========================================================
# Report Exporter
# ==========================================================

class ReportExporter:

    """
    Generates every report output from one command.
    """

    def __init__(self):

        logger.info(
            "Initializing Report Exporter..."
        )

        self.html = HTMLReportGenerator()

        self.pdf = PDFReportGenerator()

        self.json = JSONReportGenerator()

        self.storage = SQLiteStorage()

        self.storage.initialize()

    # =====================================================
    # Export
    # =====================================================

    def export(

        self,

        report: SEOAuditReport,

        batch_id: int = None,

        role: str = None,

        label: str = None

    ) -> ExportResult:

        logger.info(

            "Starting report export..."

        )

        result = ExportResult()

        try:

            # -----------------------------------------
            # HTML
            # -----------------------------------------

            logger.info(

                "Generating HTML report..."

            )

            html_path = self.html.generate(report)

            result.html_path = str(html_path)

            report.metadata["html_path"] = result.html_path

            # -----------------------------------------
            # PDF
            # -----------------------------------------

            logger.info(

                "Generating PDF report..."

            )

            result.pdf_path = str(

                self.pdf.generate(html_path)

            )

            report.metadata["pdf_path"] = result.pdf_path

            # -----------------------------------------
            # JSON
            # -----------------------------------------

            logger.info(

                "Generating JSON report..."

            )

            result.json_path = self.json.save(

                report

            )

            report.metadata["json_path"] = result.json_path

            # -----------------------------------------
            # SQLite
            # -----------------------------------------

            logger.info(

                "Saving report to database..."

            )

            result.audit_id = self.storage.save_audit(

                report,

                batch_id=batch_id,

                role=role,

                label=label

            )

            logger.success(

                "Report export completed."

            )

        except Exception as e:

            logger.exception(

                "Export failed."

            )

            result.success = False

            result.errors.append(

                str(e)

            )

        return result