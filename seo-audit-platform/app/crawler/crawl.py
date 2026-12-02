"""
Module: crawl.py

Purpose:
Crawl a webpage using Crawl4AI and save the extracted content.

Author: Ashmit Mittal
"""

from __future__ import annotations

import asyncio
import json

from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from crawl4ai import AsyncWebCrawler
from loguru import logger


# ======================================================
# Storage
# ======================================================

CRAWL_DIR = Path("data/crawls")

CRAWL_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ======================================================
# Data Model
# ======================================================

@dataclass
class CrawlResult:
    url: str
    title: str
    markdown: str
    html: str
    success: bool
    timestamp: str
    word_count: int


# ======================================================
# Page Crawler
# ======================================================

class PageCrawler:

    @staticmethod
    def create_filename(url: str) -> str:
        """
        Convert URL into a safe folder name.
        """

        parsed = urlparse(url)

        filename = parsed.netloc + parsed.path

        filename = filename.replace("/", "_")
        filename = filename.replace(":", "_")
        filename = filename.replace("?", "_")
        filename = filename.replace("&", "_")
        filename = filename.replace("=", "_")

        filename = filename.strip("_")

        return filename

    @staticmethod
    def create_page_folder(folder_name: str) -> Path:
        """
        Create folder for one crawled page.
        """

        folder = CRAWL_DIR / folder_name

        folder.mkdir(
            parents=True,
            exist_ok=True
        )

        return folder

    @staticmethod
    def save_html(folder: Path, html: str):

        file_path = folder / "page.html"

        file_path.write_text(
            html,
            encoding="utf-8"
        )

    @staticmethod
    def save_markdown(folder: Path, markdown: str):

        file_path = folder / "page.md"

        file_path.write_text(
            markdown,
            encoding="utf-8"
        )

    @staticmethod
    def save_metadata(folder: Path, metadata: dict):

        file_path = folder / "metadata.json"

        with open(
            file_path,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                metadata,
                f,
                indent=4,
                ensure_ascii=False
            )

    async def crawl(self, url: str) -> CrawlResult:

        logger.info(f"Crawling: {url}")

        async with AsyncWebCrawler() as crawler:

            result = await crawler.arun(url=url)

            if not result.success:

                logger.error(f"Failed: {url}")

                return CrawlResult(
                    url=url,
                    title="",
                    markdown="",
                    html="",
                    success=False,
                    timestamp=datetime.now().isoformat(),
                    word_count=0,
                )

            filename = self.create_filename(url)

            page_folder = self.create_page_folder(
                filename
            )

            html = result.html

            markdown = result.markdown.raw_markdown

            title = ""

            try:
                title = result.metadata.get(
                    "title",
                    ""
                )
            except Exception:
                pass

            self.save_html(
                page_folder,
                html
            )

            self.save_markdown(
                page_folder,
                markdown
            )

            metadata = {

                "url": url,

                "title": title,

                "timestamp": datetime.now().isoformat(),

                "success": True,

                "word_count": len(
                    markdown.split()
                )

            }

            self.save_metadata(
                page_folder,
                metadata
            )

            logger.success(
                f"Finished: {url}"
            )

            return CrawlResult(

                url=url,

                title=title,

                markdown=markdown,

                html=html,

                success=True,

                timestamp=datetime.now().isoformat(),

                word_count=len(
                    markdown.split()
                )
            )


# ======================================================
# Testing
# ======================================================

async def main():

    crawler = PageCrawler()

    page = await crawler.crawl(

        "https://example.com"

    )

    print()

    print(asdict(page))


if __name__ == "__main__":
    asyncio.run(main())