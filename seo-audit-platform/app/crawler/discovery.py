"""
Module: discovery.py

Purpose:
Discover all crawlable URLs for a website.

Author: Ashmit Mittal
"""

from __future__ import annotations

import requests
import xml.etree.ElementTree as ET

from urllib.parse import urljoin
from urllib.parse import urlparse

from loguru import logger


COMMON_SITEMAPS = [
    "/sitemap.xml",
    "/sitemap_index.xml",
    "/sitemap-index.xml",
    "/sitemap/sitemap.xml",
]


class WebsiteDiscovery:

    def __init__(self, base_url: str):

        self.base_url = self.normalize_url(base_url)

    @staticmethod
    def normalize_url(url: str) -> str:

        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        return url.rstrip("/")

    def get_robots_url(self) -> str:

        return f"{self.base_url}/robots.txt"

    def fetch_robots(self) -> str | None:

        try:

            response = requests.get(
                self.get_robots_url(),
                timeout=20
            )

            if response.status_code == 200:
                logger.info("robots.txt found")
                return response.text

            logger.warning("robots.txt not found")
            return None

        except Exception as e:

            logger.error(e)
            return None

    def extract_sitemaps(self, robots_content: str) -> list[str]:

        sitemaps = []

        if not robots_content:
            return sitemaps

        for line in robots_content.splitlines():

            if line.lower().startswith("sitemap:"):

                sitemap = line.split(":", 1)[1].strip()

                sitemaps.append(sitemap)

        return sitemaps

    def discover_sitemaps(self) -> list[str]:

        robots = self.fetch_robots()

        sitemaps = self.extract_sitemaps(robots)

        if sitemaps:
            return sitemaps

        logger.info("Trying common sitemap locations...")

        discovered = []

        for path in COMMON_SITEMAPS:

            url = urljoin(self.base_url, path)

            try:

                response = requests.get(url, timeout=20)

                if response.status_code == 200:

                    discovered.append(url)

            except Exception:
                pass

        return discovered

    def parse_sitemap(self, sitemap_url: str) -> list[str]:

        urls = []

        try:

            response = requests.get(sitemap_url, timeout=30)

            response.raise_for_status()

            root = ET.fromstring(response.content)

            namespace = {
                "sm": "http://www.sitemaps.org/schemas/sitemap/0.9"
            }

            # Normal sitemap

            for loc in root.findall(".//sm:url/sm:loc", namespace):

                urls.append(loc.text)

            # Sitemap index

            for loc in root.findall(".//sm:sitemap/sm:loc", namespace):

                urls.extend(self.parse_sitemap(loc.text))

        except Exception as e:

            logger.error(e)

        return urls

    def discover(self) -> list[str]:

        all_urls = []

        sitemaps = self.discover_sitemaps()

        for sitemap in sitemaps:

            urls = self.parse_sitemap(sitemap)

            all_urls.extend(urls)

        unique = sorted(set(all_urls))

        logger.success(f"Discovered {len(unique)} URLs")

        return unique


if __name__ == "__main__":

    website = WebsiteDiscovery(
        "https://tiquetesdevuelos.com"
    )

    urls = website.discover()

    for url in urls[:20]:

        print(url)