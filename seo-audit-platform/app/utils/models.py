"""
Shared data models used across the project.
"""

from dataclasses import dataclass, field
from typing import Dict, List


# =====================================================
# Crawl Result
# =====================================================

@dataclass
class CrawlResult:
    url: str
    title: str
    markdown: str
    html: str
    success: bool
    timestamp: str
    word_count: int


# =====================================================
# Parsed Page
# =====================================================

@dataclass
class ParsedPage:

    # Basic Information
    url: str = ""
    title: str = ""
    language: str = ""
    charset: str = ""
    canonical: str = ""
    meta_description: str = ""
    meta_robots: str = ""
    viewport: str = ""
    timestamp: str = ""

    # Headings
    h1: List[str] = field(default_factory=list)
    h2: List[str] = field(default_factory=list)
    h3: List[str] = field(default_factory=list)
    h4: List[str] = field(default_factory=list)

    # Links
    internal_links: List[str] = field(default_factory=list)
    external_links: List[str] = field(default_factory=list)
    all_links: List[Dict] = field(default_factory=list)

    # Images
    images: List[Dict] = field(default_factory=list)

    # Structured Data
    schemas: List[Dict] = field(default_factory=list)

    # Open Graph
    open_graph: Dict = field(default_factory=dict)

    # Twitter Cards
    twitter_cards: Dict = field(default_factory=dict)

    # Content
    text_content: str = ""
    word_count: int = 0
    paragraph_count: int = 0
    table_count: int = 0
    list_count: int = 0
    button_count: int = 0
    form_count: int = 0
    sentences: int = 0
    average_sentence_length: float = 0.0


# =====================================================
# Analyzer Result
# =====================================================

@dataclass
class AnalyzerResult:

    analyzer: str

    score: int

    status: str

    issues: List[str] = field(default_factory=list)

    recommendations: List[str] = field(default_factory=list)

    details: Dict = field(default_factory=dict)