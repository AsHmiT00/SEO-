import asyncio

from app.crawler.crawl import PageCrawler
from app.crawler.parser import HTMLParser

from app.analyzers.seo_engine import SEOEngine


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

    reports = SEOEngine().analyze(page)

    print("\n")
    print("=" * 70)
    print("SEO REPORT")
    print("=" * 70)

    for report in reports:

        print()

        print(report)


if __name__ == "__main__":
    asyncio.run(main())