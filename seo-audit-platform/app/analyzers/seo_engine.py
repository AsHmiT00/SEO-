"""
Module: seo_engine.py

Purpose:
Run all analyzers and build the final SEOAuditReport.
"""

from app.analyzers.title_analyzer import TitleAnalyzer
from app.analyzers.meta_analyzer import MetaAnalyzer
from app.analyzers.heading_analyzer import HeadingAnalyzer
from app.analyzers.image_analyzer import ImageAnalyzer
from app.analyzers.link_analyzer import LinkAnalyzer
from app.analyzers.content_analyzer import ContentAnalyzer
from app.analyzers.schema_analyzer import SchemaAnalyzer
from app.analyzers.keyword_analyzer import KeywordAnalyzer

from app.reports.report_builder import ReportBuilder


class SEOEngine:

    def __init__(self):

        self.analyzers = {

            "title": TitleAnalyzer(),

            "meta": MetaAnalyzer(),

            "heading": HeadingAnalyzer(),

            "image": ImageAnalyzer(),

            "link": LinkAnalyzer(),

            "content": ContentAnalyzer(),

            "schema": SchemaAnalyzer(),

            "keyword": KeywordAnalyzer()

        }

        self.builder = ReportBuilder()

    # --------------------------------------------------------

    def analyze(self, page):

        analyzer_results = {}

        for name, analyzer in self.analyzers.items():

            result = analyzer.analyze(page)

            analyzer_results[name] = result

        report = self.builder.build(

            page,

            analyzer_results

        )

        return report