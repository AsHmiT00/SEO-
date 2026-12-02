import asyncio

from app.crawler.crawl import PageCrawler
from app.crawler.parser import HTMLParser

from app.analyzers.title_analyzer import TitleAnalyzer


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

    analyzer = TitleAnalyzer()

    report = analyzer.analyze(page)

    print(report)


asyncio.run(main())