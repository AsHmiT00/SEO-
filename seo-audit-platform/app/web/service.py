"""
Audit Service

Runs the complete SEO audit pipeline for a single URL, and
orchestrates running it for a batch of URLs (e.g. your site +
several competitors) concurrently.
"""

import asyncio

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from loguru import logger

from app.crawler.crawl import PageCrawler
from app.crawler.parser import HTMLParser

from app.analyzers.title_analyzer import TitleAnalyzer
from app.analyzers.meta_analyzer import MetaAnalyzer
from app.analyzers.heading_analyzer import HeadingAnalyzer
from app.analyzers.image_analyzer import ImageAnalyzer
from app.analyzers.link_analyzer import LinkAnalyzer
from app.analyzers.content_analyzer import ContentAnalyzer
from app.analyzers.schema_analyzer import SchemaAnalyzer
from app.analyzers.keyword_analyzer import KeywordAnalyzer

from app.reports.report_builder import ReportBuilder
from app.reports.exporter import ReportExporter
from app.storage.sqlite_storage import SQLiteStorage

# Maximum number of sites crawled at the same time in a batch.
# Crawl4AI/Playwright launches a browser per crawl, so this keeps
# memory/CPU bounded rather than firing off dozens of browsers at once.
MAX_BATCH_CONCURRENCY = 3


# ==========================================================
# Result Types
# ==========================================================

@dataclass
class SiteAuditOutcome:
    """
    Per-URL result of a batch audit -- either a successful export
    summary or an error, so one bad competitor URL doesn't sink the
    whole batch.
    """

    url: str
    role: str  # "primary" | "competitor"
    success: bool
    audit_id: Optional[int] = None
    score: Optional[float] = None
    grade: Optional[str] = None
    html_path: Optional[str] = None
    pdf_path: Optional[str] = None
    json_path: Optional[str] = None
    error: Optional[str] = None


@dataclass
class BatchAuditResult:

    batch_id: int
    label: Optional[str]
    results: List[SiteAuditOutcome] = field(default_factory=list)


# ==========================================================
# Audit Service
# ==========================================================

class AuditService:

    def __init__(self):

        self.exporter = ReportExporter()

        self.storage = SQLiteStorage()
        self.storage.initialize()

        self.analyzers = {
            "title": TitleAnalyzer(),
            "meta": MetaAnalyzer(),
            "heading": HeadingAnalyzer(),
            "image": ImageAnalyzer(),
            "link": LinkAnalyzer(),
            "content": ContentAnalyzer(),
            "schema": SchemaAnalyzer(),
            "keyword": KeywordAnalyzer(),
        }

    # ------------------------------------------------------
    # Single-URL Audit
    # ------------------------------------------------------

    async def build_report(self, url: str):

        crawler = PageCrawler()

        crawl_result = await crawler.crawl(url)

        if not crawl_result.success:

            raise ValueError(
                f"Failed to crawl '{url}'. The site may be down, "
                "blocking automated access, or unreachable."
            )

        parser = HTMLParser(
            crawl_result.url,
            crawl_result.html,
        )

        page = parser.parse()

        page.timestamp = crawl_result.timestamp

        analyzer_results = {}

        for name, analyzer in self.analyzers.items():

            analyzer_results[name] = analyzer.analyze(page)

        report = ReportBuilder().build(
            page,
            analyzer_results,
        )

        return report

    def export_report(
        self,
        report,
        batch_id: int = None,
        role: str = None,
        label: str = None,
    ):

        return self.exporter.export(
            report,
            batch_id=batch_id,
            role=role,
            label=label,
        )

    # ------------------------------------------------------
    # Batch Audit (our site + competitors)
    # ------------------------------------------------------

    async def build_batch(

        self,

        urls: List[str],

        primary_url: Optional[str] = None,

        labels: Optional[Dict[str, str]] = None,

        batch_label: Optional[str] = None,

    ) -> BatchAuditResult:
        """
        Audits every URL in `urls`, tagging `primary_url` (if given)
        as role="primary" and everything else as role="competitor".
        All results -- successes and failures -- are grouped under
        one batch_id so they can be fetched and compared together.
        """

        labels = labels or {}

        batch_id = self.storage.create_batch(batch_label)

        semaphore = asyncio.Semaphore(MAX_BATCH_CONCURRENCY)

        async def run_one(url: str) -> SiteAuditOutcome:

            role = "primary" if url == primary_url else "competitor"
            label = labels.get(url)

            async with semaphore:

                try:

                    report = await self.build_report(url)

                    export = await asyncio.to_thread(
                        self.export_report,
                        report,
                        batch_id,
                        role,
                        label,
                    )

                    if not export.success:

                        return SiteAuditOutcome(
                            url=url,
                            role=role,
                            success=False,
                            error="; ".join(export.errors) or "Export failed.",
                        )

                    return SiteAuditOutcome(
                        url=url,
                        role=role,
                        success=True,
                        audit_id=export.audit_id,
                        score=round(report.overall_score, 2),
                        grade=report.overall_grade,
                        html_path=export.html_path,
                        pdf_path=export.pdf_path,
                        json_path=export.json_path,
                    )

                except Exception as e:

                    logger.exception(f"Batch audit failed for {url}")

                    return SiteAuditOutcome(
                        url=url,
                        role=role,
                        success=False,
                        error=str(e),
                    )

        outcomes = await asyncio.gather(
            *(run_one(url) for url in urls)
        )

        return BatchAuditResult(
            batch_id=batch_id,
            label=batch_label,
            results=list(outcomes),
        )
