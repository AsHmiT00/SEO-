"""
Module: parser.py

Purpose:
Parse HTML and extract structured SEO information.
"""

import json
import re
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

from app.utils.models import ParsedPage


class HTMLParser:

    def __init__(self, url: str, html: str):

        self.url = url
        self.html = html
        self.soup = BeautifulSoup(html, "lxml")

    # ==================================================
    # Basic SEO
    # ==================================================

    def get_title(self):

        title = self.soup.find("title")

        return title.get_text(strip=True) if title else ""

    def get_meta_description(self):

        tag = self.soup.find(
            "meta",
            attrs={"name": "description"}
        )

        if tag:
            return tag.get("content", "")

        return ""

    def get_canonical(self):

        tag = self.soup.find(
            "link",
            attrs={"rel": "canonical"}
        )

        if tag:
            return tag.get("href", "")

        return ""

    def get_language(self):

        html = self.soup.find("html")

        if html:
            return html.get("lang", "")

        return ""

    # ==================================================
    # Headings
    # ==================================================

    def get_headings(self, tag):

        return [

            h.get_text(strip=True)

            for h in self.soup.find_all(tag)

        ]

    # ==================================================
    # Links
    # ==================================================

    def get_links(self):

        internal_links = []
        external_links = []
        all_links = []

        base_domain = urlparse(self.url).netloc

        seen = set()

        for link in self.soup.find_all("a", href=True):

            href = link["href"].strip()

            if not href:
                continue

            if href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue

            href = urljoin(self.url, href)

            href = href.split("#")[0]

            href = href.rstrip("/")

            if href in seen:
                continue

            seen.add(href)

            domain = urlparse(href).netloc

            anchor = link.get_text(" ", strip=True)

            rel = link.get("rel", [])

            nofollow = "nofollow" in rel

            data = {

                "url": href,

                "anchor": anchor,

                "nofollow": nofollow,

                "internal": domain == base_domain

            }

            all_links.append(data)

            if domain == base_domain:
                internal_links.append(href)
            else:
                external_links.append(href)

        return internal_links, external_links, all_links

    # ==================================================
    # Images
    # ==================================================

    def get_images(self):

        images = []

        for img in self.soup.find_all("img"):

            src = img.get("src", "")

            filename = src.split("/")[-1] if src else ""

            images.append({

                "src": src,

                "filename": filename,

                "alt": img.get("alt", ""),

                "title": img.get("title", ""),

                "loading": img.get("loading", ""),

                "width": img.get("width", ""),

                "height": img.get("height", "")

            })

        return images

    # ==================================================
    # Structured Data (JSON-LD)
    # ==================================================

    def get_schemas(self):

        schemas = []

        scripts = self.soup.find_all(

            "script",

            attrs={"type": "application/ld+json"}

        )

        for script in scripts:

            try:

                if script.string:

                    data = json.loads(script.string)

                    schemas.append(data)

            except Exception:

                continue

        return schemas

    # ==================================================
    # Content
    # ==================================================

    def get_text_content(self):

        return self.soup.get_text(" ", strip=True)

    def sentence_count(self, text):

        sentences = re.split(r"[.!?]+", text)

        sentences = [s for s in sentences if s.strip()]

        return len(sentences)

    def average_sentence_length(self, text):

        sentences = self.sentence_count(text)

        words = len(text.split())

        if sentences == 0:
            return 0

        return round(words / sentences, 2)

    # ==================================================
    # Main Parse
    # ==================================================

    def parse(self):

        internal, external, all_links = self.get_links()

        text_content = self.get_text_content()

        page = ParsedPage(

            url=self.url,

            title=self.get_title(),

            language=self.get_language(),

            canonical=self.get_canonical(),

            meta_description=self.get_meta_description(),

            timestamp="",

            h1=self.get_headings("h1"),

            h2=self.get_headings("h2"),

            h3=self.get_headings("h3"),

            internal_links=internal,

            external_links=external,

            all_links=all_links,

            images=self.get_images(),

            schemas=self.get_schemas(),

            text_content=text_content,

            word_count=len(text_content.split()),

            paragraph_count=len(
                self.soup.find_all("p")
            ),

            table_count=len(
                self.soup.find_all("table")
            ),

            list_count=len(
                self.soup.find_all(["ul", "ol"])
            ),

            button_count=len(
                self.soup.find_all("button")
            ),

            form_count=len(
                self.soup.find_all("form")
            ),

            sentences=self.sentence_count(
                text_content
            ),

            average_sentence_length=self.average_sentence_length(
                text_content
            )

        )

        return page