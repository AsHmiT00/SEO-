from app.crawler.crawl import PageCrawler
from app.crawler.parser import HTMLParser

import asyncio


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

    print(page)


asyncio.run(main())