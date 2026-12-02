import asyncio

from app.crawler.crawl import PageCrawler
from app.crawler.parser import HTMLParser

from app.analyzers.meta_analyzer import MetaAnalyzer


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

    analyzer = MetaAnalyzer()

    print(
        analyzer.analyze(page)
    )

asyncio.run(main())