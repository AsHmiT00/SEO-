import asyncio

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


async def main():

    # --------------------------------------------------
    # Crawl
    # --------------------------------------------------

    crawler = PageCrawler()

    crawl_result = await crawler.crawl(
        "https://example.com"
    )

    if not crawl_result.success:
        print("Crawling Failed")
        return

    # --------------------------------------------------
    # Parse
    # --------------------------------------------------

    parser = HTMLParser(
        crawl_result.url,
        crawl_result.html
    )

    page = parser.parse()

    page.timestamp = crawl_result.timestamp

    # --------------------------------------------------
    # Run Analyzers
    # --------------------------------------------------

    analyzers = {

        "title": TitleAnalyzer(),

        "meta": MetaAnalyzer(),

        "heading": HeadingAnalyzer(),

        "image": ImageAnalyzer(),

        "link": LinkAnalyzer(),

        "content": ContentAnalyzer(),

        "schema": SchemaAnalyzer(),

        "keyword": KeywordAnalyzer()

    }

    analyzer_results = {}

    for name, analyzer in analyzers.items():

        analyzer_results[name] = analyzer.analyze(page)

    # --------------------------------------------------
    # Build Report
    # --------------------------------------------------

    builder = ReportBuilder()

    report = builder.build(

        page,

        analyzer_results

    )

    # --------------------------------------------------
    # Print Report
    # --------------------------------------------------

    print()

    print("=" * 80)
    print("SEO AUDIT REPORT")
    print("=" * 80)

    print()

    print(f"URL                : {report.url}")
    print(f"Timestamp          : {report.timestamp}")
    print(f"Version            : {report.version}")

    print()

    print(f"Overall Score      : {report.overall_score}")
    print(f"Overall Grade      : {report.overall_grade}")

    print()

    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)

    print(report.summary)

    print()

    print("=" * 80)
    print("STATISTICS")
    print("=" * 80)

    print(report.statistics)

    print()

    print("=" * 80)
    print("ANALYZER SCORES")
    print("=" * 80)

    for analyzer, score in report.analyzer_scores.items():

        print(f"{analyzer:<15}: {score}")

    print()

    print("=" * 80)
    print("ISSUES")
    print("=" * 80)

    for issue in report.issues:

        print(issue)

    print()

    print("=" * 80)
    print("RECOMMENDATIONS")
    print("=" * 80)

    for recommendation in report.recommendations:

        print(recommendation)

    print()

    print("=" * 80)
    print("METADATA")
    print("=" * 80)

    for key, value in report.metadata.items():

        print(f"{key} : {value}")


if __name__ == "__main__":

    asyncio.run(main())