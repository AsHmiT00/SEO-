"""
Module: json_report.py

Purpose:
Generate a JSON representation of an SEOAuditReport.
"""

from __future__ import annotations

import json

from dataclasses import asdict
from pathlib import Path

from loguru import logger

from app.reports.audit_report import SEOAuditReport


class JSONReportGenerator:

    """
    Generates JSON reports.
    """

    def __init__(

        self,

        output_directory: str = "reports/json"

    ):

        self.output_directory = Path(output_directory)

        self.output_directory.mkdir(

            parents=True,

            exist_ok=True

        )

    # =====================================================

    def _default_serializer(

        self,

        obj

    ):

        """
        Fallback serializer.
        """

        try:

            return asdict(obj)

        except Exception:

            return str(obj)

    # =====================================================

    def build_dict(

        self,

        report: SEOAuditReport

    ) -> dict:

        logger.info(

            "Building JSON dictionary..."

        )

        return asdict(report)

    # =====================================================

    def build_json(

        self,

        report: SEOAuditReport,

        indent: int = 4

    ) -> str:

        logger.info(

            "Building JSON string..."

        )

        data = self.build_dict(

            report

        )

        return json.dumps(

            data,

            indent=indent,

            default=self._default_serializer,

            ensure_ascii=False

        )

    # =====================================================

    def save(

        self,

        report: SEOAuditReport,

        filename: str | None = None

    ) -> str:

        logger.info(

            "Saving JSON report..."

        )

        if filename is None:

            filename = f"audit_{report.timestamp.replace(':','-')}.json"

        output_path = self.output_directory / filename

        output_path.write_text(

            self.build_json(report),

            encoding="utf-8"

        )

        logger.success(

            f"JSON report saved: {output_path}"

        )

        return str(output_path)