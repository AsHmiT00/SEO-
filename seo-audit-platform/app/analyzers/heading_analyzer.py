"""
Module: heading_analyzer.py

Purpose:
Production-grade Heading Structure (H1-H4) analyzer.

Pipeline:
analyze()
    -> collect_metrics()
    -> store_metrics()
    -> run_validations()
    -> build_result()
"""

from app.analyzers.base_analyzer import BaseAnalyzer
from app.analyzers.core.constants import HEADING_RULES
from app.analyzers.core.title_utils import TitleUtils

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult

try:
    import textstat
except ImportError:  # pragma: no cover
    textstat = None


class HeadingAnalyzer(BaseAnalyzer):

    analyzer_name = "Heading Analyzer"

    # --------------------------------------------------
    # Entry Point
    # --------------------------------------------------

    def analyze(
        self,
        page: ParsedPage
    ) -> AnalyzerResult:

        self.reset()

        metrics = self._collect_metrics(page)

        self._store_metrics(metrics)

        self._run_validations(metrics)

        return self.build_result()

    # --------------------------------------------------
    # Metrics Collection
    # --------------------------------------------------

    def _collect_metrics(self, page: ParsedPage) -> dict:

        h1 = page.h1 or []
        h2 = page.h2 or []
        h3 = page.h3 or []
        h4 = page.h4 or []

        title = (page.title or "").strip()

        h1_text = h1[0].strip() if h1 else ""

        title_words = set(w for w in TitleUtils.words(title) if len(w) >= 4)

        h1_words = set(TitleUtils.words(h1_text))

        keyword_overlap = list(title_words & h1_words)

        metrics = {

            "h1": h1,
            "h2": h2,
            "h3": h3,
            "h4": h4,

            "h1_count": len(h1),
            "h2_count": len(h2),
            "h3_count": len(h3),
            "h4_count": len(h4),

            "h1_text": h1_text,
            "h1_length": len(h1_text),

            "duplicate_h2": len(h2) != len(set(h2)),
            "empty_h2": [x for x in h2 if not x.strip()],
            "empty_h3": [x for x in h3 if not x.strip()],
            "empty_h4": [x for x in h4 if not x.strip()],

            "hierarchy_skips": self._hierarchy_skips(h1, h2, h3, h4),

            "keyword_overlap": keyword_overlap,

            "average_heading_length": self._average_length(h2),

            "semantic_quality": self._semantic_quality(h2)

        }

        return metrics

    # --------------------------------------------------
    # Store Metrics
    # --------------------------------------------------

    def _store_metrics(self, metrics: dict):

        for key, value in metrics.items():
            self.add_detail(key, value)

    # --------------------------------------------------
    # Validation Pipeline
    # --------------------------------------------------

    def _run_validations(self, metrics: dict):

        self._check_h1(metrics)

        self._check_h2(metrics)

        self._check_h2_lengths(metrics)

        self._check_h3(metrics)

        self._check_hierarchy(metrics)

        self._check_keyword_overlap(metrics)

        self._check_semantic_quality(metrics)

    # --------------------------------------------------
    # Rule: H1
    # --------------------------------------------------

    def _check_h1(self, metrics):

        count = metrics["h1_count"]

        if count == 0:

            self.penalize(
                code="H1_MISSING",
                issue="Missing H1 heading.",
                recommendation="Every page should contain exactly one H1.",
                penalty=HEADING_RULES["PENALTIES"]["h1_missing"],
                evidence={"h1_count": 0}
            )

            return

        if count > 1:

            self.penalize(
                code="H1_MULTIPLE",
                issue="Multiple H1 headings found.",
                recommendation="Use only one H1 per page.",
                penalty=HEADING_RULES["PENALTIES"]["h1_multiple"],
                evidence={"h1_count": count}
            )

        heading = metrics["h1_text"]

        if not heading:

            self.penalize(
                code="H1_EMPTY",
                issue="Empty H1 heading.",
                recommendation="Provide meaningful H1 text.",
                penalty=HEADING_RULES["PENALTIES"]["h1_empty"],
                evidence={}
            )

            return

        length = metrics["h1_length"]

        if length < HEADING_RULES["H1_MIN_LENGTH"]:

            self.penalize(
                code="H1_SHORT",
                issue="H1 is too short.",
                recommendation="Increase H1 length to around 20-70 characters.",
                penalty=HEADING_RULES["PENALTIES"]["h1_short"],
                evidence={"length": length}
            )

        elif length > HEADING_RULES["H1_MAX_LENGTH"]:

            self.penalize(
                code="H1_LONG",
                issue="H1 is too long.",
                recommendation="Reduce H1 length below 70 characters.",
                penalty=HEADING_RULES["PENALTIES"]["h1_long"],
                evidence={"length": length}
            )

    # --------------------------------------------------
    # Rule: H2
    # --------------------------------------------------

    def _check_h2(self, metrics):

        if metrics["h2_count"] == 0:

            self.penalize(
                code="H2_MISSING",
                issue="No H2 headings found.",
                recommendation="Use H2 headings to organize page content.",
                penalty=HEADING_RULES["PENALTIES"]["h2_missing"],
                evidence={"h2_count": 0}
            )

        if metrics["duplicate_h2"]:

            self.penalize(
                code="H2_DUPLICATE",
                issue="Duplicate H2 headings found.",
                recommendation="Use unique H2 headings.",
                penalty=HEADING_RULES["PENALTIES"]["h2_duplicate"],
                evidence={}
            )

        if metrics["empty_h2"]:

            self.penalize(
                code="H2_EMPTY",
                issue="Empty H2 headings detected.",
                recommendation="Remove or populate empty H2 headings.",
                penalty=HEADING_RULES["PENALTIES"]["h2_empty"],
                evidence={"count": len(metrics["empty_h2"])}
            )

    # --------------------------------------------------
    # Rule: H2 Count / Length
    # --------------------------------------------------

    def _check_h2_lengths(self, metrics):

        h2s = metrics["h2"]

        if len(h2s) < HEADING_RULES["MIN_H2_COUNT"]:
            return  # already flagged by H2_MISSING

        bad_lengths = [
            h for h in h2s
            if h.strip() and (
                len(h) < HEADING_RULES["H2_MIN_LENGTH"]
                or len(h) > HEADING_RULES["H2_MAX_LENGTH"]
            )
        ]

        if not bad_lengths:
            return

        self.penalize(
            code="H2_LENGTH_OUT_OF_RANGE",
            issue=(
                f"{len(bad_lengths)} H2 heading(s) are too short or "
                "too long to be descriptive section headers."
            ),
            recommendation=(
                f"Keep H2 headings between {HEADING_RULES['H2_MIN_LENGTH']} "
                f"and {HEADING_RULES['H2_MAX_LENGTH']} characters."
            ),
            penalty=HEADING_RULES["PENALTIES"]["h2_empty"],
            evidence={"headings": bad_lengths}
        )

    # --------------------------------------------------
    # Rule: H3
    # --------------------------------------------------

    def _check_h3(self, metrics):

        if metrics["empty_h3"]:

            self.penalize(
                code="H3_EMPTY",
                issue="Empty H3 headings detected.",
                recommendation="Populate or remove empty H3 headings.",
                penalty=HEADING_RULES["PENALTIES"]["h3_empty"],
                evidence={"count": len(metrics["empty_h3"])}
            )

    # --------------------------------------------------
    # Rule: Heading Hierarchy
    # --------------------------------------------------

    def _hierarchy_skips(self, h1, h2, h3, h4) -> list:

        skips = []

        if not h1 and (h2 or h3 or h4):
            skips.append("H1 missing but lower headings present.")

        if not h2 and h3:
            skips.append("H3 used without any H2.")

        if not h3 and h4:
            skips.append("H4 used without any H3.")

        return skips

    def _check_hierarchy(self, metrics):

        for skip in metrics["hierarchy_skips"]:

            self.penalize(
                code="HEADING_HIERARCHY_SKIP",
                issue=skip,
                recommendation="Maintain a logical heading hierarchy (H1 > H2 > H3 > H4).",
                penalty=HEADING_RULES["PENALTIES"]["hierarchy_skip"],
                evidence={}
            )

    # --------------------------------------------------
    # Rule: Keyword Presence in H1
    # --------------------------------------------------

    def _check_keyword_overlap(self, metrics):

        if not metrics["h1_text"]:
            return

        if metrics["keyword_overlap"]:
            return

        self.penalize(
            code="H1_KEYWORD_MISSING",
            issue="H1 shares no keywords with the page title.",
            recommendation="Align the H1 with the page's primary topic/title.",
            penalty=HEADING_RULES["PENALTIES"]["keyword_missing_h1"],
            evidence={}
        )

    def _check_semantic_quality(self, metrics):

        score = metrics["semantic_quality"]

        if score is None:
            return

        if score < HEADING_RULES["H2_READABILITY_FLOOR"]:

            self.penalize(
                code="HEADING_LOW_SEMANTIC_QUALITY",
                issue="H2 headings are difficult to read or overly complex.",
                recommendation="Simplify H2 wording so it clearly describes each section.",
                penalty=HEADING_RULES["PENALTIES"]["low_semantic_quality"],
                evidence={"semantic_quality": score}
            )

    # --------------------------------------------------
    # Informational Helpers
    # --------------------------------------------------

    def _average_length(self, headings) -> float:

        if not headings:
            return 0.0

        return round(
            sum(len(h) for h in headings) / len(headings),
            2
        )

    def _semantic_quality(self, headings) -> float:
        """
        Approximate semantic/readability quality of H2 headings
        using average Flesch reading ease across all headings.
        """

        if not headings or textstat is None:
            return None

        joined = ". ".join(h for h in headings if h.strip())

        if not joined:
            return None

        try:
            return round(textstat.flesch_reading_ease(joined), 2)
        except Exception:
            return None
