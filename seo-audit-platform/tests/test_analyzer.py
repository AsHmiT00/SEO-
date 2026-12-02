"""
test_analyzers.py

Quick manual test harness for the upgraded analyzers.
Run from the project root:

    python test_analyzers.py

This does NOT crawl the web. It builds a realistic ParsedPage
by hand so you can sanity-check analyzer output before wiring
up a full audit through FastAPI.
"""

from app.analyzers.seo_engine import SEOEngine
from app.utils.models import ParsedPage


def build_sample_page() -> ParsedPage:

    text = (
        "Book cheap flights to Paris with our travel experts. "
        "According to research, our certified agents help you find the "
        "best deals every day. "
    ) * 25

    return ParsedPage(
        url="https://example.com/paris-flights",
        title="Best Cheap Flights to Paris 2026 | TravelCo",
        meta_description=(
            "Find the best cheap flights to Paris and book your dream "
            "trip today with exclusive deals and offers."
        ),
        h1=["Best Cheap Flights to Paris"],
        h2=["Why book with us", "Top destinations", "Customer reviews"],
        h3=[],
        internal_links=[
            "https://example.com/a",
            "https://example.com/b",
            "https://example.com/c",
        ],
        external_links=["https://partner-airline.com"],
        all_links=[
            {"url": "https://example.com/a", "anchor": "flight deals", "nofollow": False, "internal": True},
            {"url": "https://example.com/b", "anchor": "travel guide", "nofollow": False, "internal": True},
            {"url": "https://example.com/c", "anchor": "customer reviews", "nofollow": False, "internal": True},
            {"url": "https://partner-airline.com", "anchor": "partner airline", "nofollow": False, "internal": False},
        ],
        images=[
            {
                "src": "/img/eiffel-tower-paris.webp",
                "filename": "eiffel-tower-paris.webp",
                "alt": "Eiffel Tower in Paris at sunset",
                "width": "800",
                "height": "600",
                "loading": "lazy",
            },
            {
                "src": "/img/flight_1.jpg",
                "filename": "flight_1.jpg",
                "alt": "",
                "width": "",
                "height": "",
                "loading": "",
            },
        ],
        schemas=[
            {"@type": "Organization", "name": "TravelCo", "url": "https://example.com"},
            {"@type": "BreadcrumbList", "itemListElement": []},
        ],
        text_content=text,
        word_count=len(text.split()),
        paragraph_count=6,
        table_count=1,
        list_count=2,
        button_count=1,
        form_count=1,
        sentences=40,
        average_sentence_length=9.0,
    )


def main():

    page = build_sample_page()

    engine = SEOEngine()
    report = engine.analyze(page)

    print("=" * 60)
    print(f"Overall score: {report.overall_score}  Grade: {report.overall_grade}")
    print("=" * 60)

    for name, result in report.analyzer_results.items():

        print(f"\n[{name.upper()}]  score={result.score}  status={result.status}")

        for issue in result.issues:
            print(f"   - {issue}")

        if not result.issues:
            print("   (no issues)")

    print("\n" + "=" * 60)
    print("AI Context Builder output:")
    print(report.metadata["ai_context"])


if __name__ == "__main__":
    main()