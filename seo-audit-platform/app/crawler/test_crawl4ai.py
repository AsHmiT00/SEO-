import asyncio
from crawl4ai import AsyncWebCrawler


async def main():
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url="https://example.com"
        )

        print("=" * 60)
        print("SUCCESS :", result.success)
        print("=" * 60)

        if result.success:
            print("\nTITLE:\n")
            print(result.metadata.get("title"))

            print("\nMARKDOWN PREVIEW:\n")
            print(result.markdown[:1000])
        else:
            print(result.error_message)


if __name__ == "__main__":
    asyncio.run(main())