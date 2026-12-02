"""
Offline unit tests for the production-grade analyzers.

Run with:
    python -m unittest tests.test_analyzers -v

No network, no crawling, no NLP model downloads are required for
every analyzer except KeywordAnalyzer (which needs spaCy/KeyBERT
already installed, since it reuses your existing NLP pipeline).
"""

import unittest

from app.utils.models import ParsedPage

from app.analyzers.title_analyzer import TitleAnalyzer
from app.analyzers.meta_analyzer import MetaAnalyzer
from app.analyzers.heading_analyzer import HeadingAnalyzer
from app.analyzers.image_analyzer import ImageAnalyzer
from app.analyzers.link_analyzer import LinkAnalyzer
from app.analyzers.content_analyzer import ContentAnalyzer
from app.analyzers.schema_analyzer import SchemaAnalyzer


class TestTitleAnalyzer(unittest.TestCase):

    def test_good_title_scores_high(self):
        page = ParsedPage(
            title="Best Cheap Flights to Paris 2026 | TravelCo",
            h1=["Best Cheap Flights to Paris"]
        )
        result = TitleAnalyzer().analyze(page)
        self.assertGreaterEqual(result.score, 90)
        self.assertEqual(result.issues, [])

    def test_missing_title_scores_zero(self):
        page = ParsedPage(title="")
        result = TitleAnalyzer().analyze(page)
        self.assertEqual(result.score, 0)
        self.assertIn("Missing title tag.", result.issues)

    def test_generic_all_caps_title_is_penalized(self):
        page = ParsedPage(title="HOME")
        result = TitleAnalyzer().analyze(page)
        self.assertLess(result.score, 100)
        self.assertTrue(any("generic" in i.lower() for i in result.issues))
        self.assertTrue(any("caps" in i.lower() for i in result.issues))

    def test_spam_title_is_penalized(self):
        page = ParsedPage(title="BUY NOW CLICK HERE FREE FREE FREE!!!")
        result = TitleAnalyzer().analyze(page)
        self.assertTrue(any("spam" in i.lower() for i in result.issues))


class TestMetaAnalyzer(unittest.TestCase):

    def test_missing_meta_penalized_heavily(self):
        # Bare page: missing meta description AND every technical tag.
        page = ParsedPage(meta_description="", title="x")
        result = MetaAnalyzer().analyze(page)
        self.assertLess(result.score, 60)
        self.assertIn("Missing meta description.", result.issues)

    def test_noindex_is_treated_as_critical(self):
        page = ParsedPage(title="x", meta_robots="noindex, follow")
        result = MetaAnalyzer().analyze(page)
        self.assertTrue(any("noindex" in i.lower() for i in result.issues))
        self.assertLess(result.score, 40)

    def test_good_meta_with_full_technical_tags(self):
        page = ParsedPage(
            url="https://example.com/paris-flights",
            title="Best Cheap Flights to Paris",
            meta_description=(
                "Find the best cheap flights to Paris and book your "
                "dream trip today with our exclusive travel deals now."
            ),
            meta_robots="index, follow",
            canonical="https://example.com/paris-flights",
            viewport="width=device-width, initial-scale=1",
            language="en",
            charset="UTF-8",
            open_graph={"og:title": "x", "og:description": "y", "og:image": "z"},
            twitter_cards={"twitter:card": "summary"}
        )
        result = MetaAnalyzer().analyze(page)
        self.assertGreaterEqual(result.score, 75)

    def test_missing_canonical_and_viewport_penalized(self):
        page = ParsedPage(
            title="Best Cheap Flights to Paris",
            meta_description=(
                "Find the best cheap flights to Paris and book your "
                "dream trip today with our exclusive travel deals now."
            ),
            canonical="",
            viewport=""
        )
        result = MetaAnalyzer().analyze(page)
        self.assertTrue(any("canonical" in i.lower() for i in result.issues))
        self.assertTrue(any("viewport" in i.lower() for i in result.issues))


class TestHeadingAnalyzer(unittest.TestCase):

    def test_missing_h1_penalized(self):
        page = ParsedPage(title="x", h1=[], h2=[], h3=["orphan"])
        result = HeadingAnalyzer().analyze(page)
        self.assertIn("Missing H1 heading.", result.issues)
        self.assertTrue(any("H3 used without" in i for i in result.issues))

    def test_well_structured_headings(self):
        page = ParsedPage(
            title="Best Cheap Flights to Paris",
            h1=["Best Cheap Flights to Paris 2026"],
            h2=["Why book with us", "Top destinations"],
            h3=[]
        )
        result = HeadingAnalyzer().analyze(page)
        self.assertEqual(result.score, 100)


class TestImageAnalyzer(unittest.TestCase):

    def test_no_images_penalized(self):
        result = ImageAnalyzer().analyze(ParsedPage(images=[]))
        self.assertIn("No images found.", result.issues)

    def test_missing_alt_and_broken_image(self):
        images = [
            {"src": "", "filename": "a.png", "alt": "", "width": "", "height": "", "loading": ""},
            {"src": "/x.webp", "filename": "eiffel-tower-sunset.webp", "alt": "Eiffel Tower at sunset",
             "width": "800", "height": "600", "loading": "lazy"},
        ]
        result = ImageAnalyzer().analyze(ParsedPage(images=images))
        self.assertTrue(any("missing or empty source" in i for i in result.issues))


class TestLinkAnalyzer(unittest.TestCase):

    def test_no_links_penalized(self):
        result = LinkAnalyzer().analyze(ParsedPage(all_links=[]))
        self.assertIn("No links found.", result.issues)

    def test_generic_anchor_and_http_penalized(self):
        links = [
            {"url": "http://site.com/a", "anchor": "click here", "nofollow": False, "internal": True},
        ]
        result = LinkAnalyzer().analyze(ParsedPage(all_links=links))
        self.assertTrue(any("Generic anchor" in i for i in result.issues))
        self.assertTrue(any("HTTP" in i for i in result.issues))


class TestContentAnalyzer(unittest.TestCase):

    def test_thin_content_penalized(self):
        page = ParsedPage(text_content="Too short.", word_count=2)
        result = ContentAnalyzer().analyze(page)
        self.assertIn("Thin content detected.", result.issues)

    def test_rich_content_scores_well(self):
        text = ("This is a simple sentence about travel. " * 60)
        page = ParsedPage(
            text_content=text,
            word_count=len(text.split()),
            paragraph_count=6,
            table_count=1,
            list_count=1,
            button_count=1,
            form_count=1,
            sentences=60,
            average_sentence_length=7.0
        )
        result = ContentAnalyzer().analyze(page)
        self.assertGreaterEqual(result.score, 85)


class TestNewlyWiredChecks(unittest.TestCase):

    def test_h2_length_out_of_range_flagged(self):
        page = ParsedPage(
            title="Best Cheap Flights to Paris",
            h1=["Best Cheap Flights to Paris"],
            h2=["Info"],  # too short to be a real H2
        )
        result = HeadingAnalyzer().analyze(page)
        self.assertTrue(any("too short or" in i for i in result.issues))

    def test_oversized_image_flagged(self):
        images = [{
            "src": "/x/huge.jpg", "filename": "huge-banner-image.jpg",
            "alt": "Huge banner image", "width": "4000", "height": "3000",
            "loading": "lazy"
        }]
        result = ImageAnalyzer().analyze(ParsedPage(images=images))
        self.assertTrue(any("unusually large dimensions" in i for i in result.issues))

    def test_orphan_page_zero_internal_links_flagged(self):
        links = [
            {"url": "https://partner.com", "anchor": "partner site", "nofollow": False, "internal": False}
        ]
        result = LinkAnalyzer().analyze(ParsedPage(all_links=links))
        self.assertTrue(any("zero internal outbound links" in i for i in result.issues))

    def test_duplicate_sentences_flagged(self):
        sentence = "Book your dream vacation with our amazing travel deals today. "
        text = sentence * 10
        page = ParsedPage(
            text_content=text,
            word_count=len(text.split()),
            paragraph_count=5, table_count=1, list_count=1,
            button_count=1, form_count=1, sentences=10,
            average_sentence_length=10.0
        )
        result = ContentAnalyzer().analyze(page)
        self.assertTrue(any("repeated" in i.lower() for i in result.issues))


class TestSchemaAnalyzer(unittest.TestCase):

    def test_no_schema_penalized(self):
        result = SchemaAnalyzer().analyze(ParsedPage(schemas=[]))
        self.assertIn("No structured data found.", result.issues)

    def test_incomplete_schema_flagged(self):
        schemas = [{"@type": "Article", "headline": "Best flights"}]  # missing "author"
        result = SchemaAnalyzer().analyze(ParsedPage(schemas=schemas))
        self.assertTrue(any("missing recommended fields" in i for i in result.issues))


if __name__ == "__main__":
    unittest.main()
