import asyncio

from app.crawler.crawl import PageCrawler
from app.crawler.parser import HTMLParser

from app.analyzers.keyword_analyzer import KeywordAnalyzer


async def main():

    crawler = PageCrawler()

    result = await crawler.crawl(

        "https://example.com"

    )

    parser = HTMLParser(

        result.url,

        result.html

    )

    page = parser.parse()

    analyzer = KeywordAnalyzer()

    report = analyzer.analyze(page)

    print()

    print(report)


asyncio.run(main())