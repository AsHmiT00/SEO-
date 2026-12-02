"""
Module: title_analyzer.py

Purpose:
Production-grade Title Tag analyzer.

Pipeline:
analyze()
    -> collect_metrics()
    -> store_metrics()
    -> run_validations()
    -> build_result()
"""

import re

from app.analyzers.base_analyzer import BaseAnalyzer
from app.analyzers.core.constants import TITLE_RULES
from app.analyzers.core.title_utils import TitleUtils

from app.nlp.intent_classifier import IntentClassifier

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult

try:
    import textstat
except ImportError:  # pragma: no cover
    textstat = None


class TitleAnalyzer(BaseAnalyzer):

    analyzer_name = "Title Analyzer"

    def __init__(self):

        super().__init__()

        self.intent_classifier = IntentClassifier()

    # --------------------------------------------------
    # Entry Point
    # --------------------------------------------------

    def analyze(
        self,
        page: ParsedPage
    ) -> AnalyzerResult:

        self.reset()

        title = (page.title or "").strip()

        h1 = (page.h1[0].strip() if page.h1 else "")

        metrics = self._collect_metrics(title, h1)

        self._store_metrics(metrics)

        self._run_validations(metrics)

        return self.build_result()

    # --------------------------------------------------
    # Metrics Collection
    # --------------------------------------------------

    def _collect_metrics(
        self,
        title: str,
        h1: str
    ) -> dict:

        words = TitleUtils.words(title)

        metrics = {

            "title": title,

            "exists": bool(title),

            "character_length": len(title),

            "word_count": len(words),

            "pixel_width": TitleUtils.estimate_pixel_width(title),

            "duplicate_ratio": TitleUtils.duplicate_ratio(words),

            "has_separator": TitleUtils.has_separator(title),

            "words": words,

            "is_generic": self._is_generic(title),

            "capitalization": self._capitalization_style(title),

            "spam_score": self._spam_score(title),

            "readability_score": self._readability_score(title),

            "brand_segment": self._brand_segment(title),

            "keyword_overlap": self._keyword_overlap(title, h1),

            "ctr_signals": self._ctr_signals(title),

            "search_intent": (
                self.intent_classifier.classify(title)
                if title else
                {"intent": "Unknown", "confidence": 0, "scores": {}}
            )

        }

        return metrics

    # --------------------------------------------------
    # Store Metrics
    # --------------------------------------------------

    def _store_metrics(
        self,
        metrics: dict
    ):

        for key, value in metrics.items():

            self.add_detail(key, value)

    # --------------------------------------------------
    # Validation Pipeline
    # --------------------------------------------------

    def _run_validations(
        self,
        metrics: dict
    ):

        self._check_exists(metrics)

        if not metrics["exists"]:
            return

        self._check_length(metrics)

        self._check_word_count(metrics)

        self._check_pixel_width(metrics)

        self._check_duplicate_words(metrics)

        self._check_separator(metrics)

        self._check_generic(metrics)

        self._check_capitalization(metrics)

        self._check_spam(metrics)

        self._check_readability(metrics)

        self._check_keyword_position(metrics)

    # --------------------------------------------------
    # Rule: Existence
    # --------------------------------------------------

    def _check_exists(self, metrics):

        if metrics["exists"]:
            return

        self.penalize(
            code="TITLE_MISSING",
            issue="Missing title tag.",
            recommendation="Add a unique, descriptive title tag.",
            penalty=TITLE_RULES["PENALTIES"]["missing"],
            evidence={"title": ""}
        )

    # --------------------------------------------------
    # Rule: Character Length
    # --------------------------------------------------

    def _check_length(self, metrics):

        length = metrics["character_length"]

        if length < TITLE_RULES["MIN_LENGTH"]:

            self.penalize(
                code="TITLE_SHORT",
                issue="Title is too short.",
                recommendation="Increase title length to 30-60 characters.",
                penalty=TITLE_RULES["PENALTIES"]["short"],
                evidence={"current": length, "recommended": "30-60"}
            )

        elif length > TITLE_RULES["MAX_LENGTH"]:

            self.penalize(
                code="TITLE_LONG",
                issue="Title is too long.",
                recommendation="Reduce title length below 60 characters.",
                penalty=TITLE_RULES["PENALTIES"]["long"],
                evidence={"current": length, "recommended": "30-60"}
            )

    # --------------------------------------------------
    # Rule: Word Count
    # --------------------------------------------------

    def _check_word_count(self, metrics):

        count = metrics["word_count"]

        if count < TITLE_RULES["MIN_WORDS"]:

            self.penalize(
                code="TITLE_FEW_WORDS",
                issue="Title has too few words.",
                recommendation=(
                    f"Use at least {TITLE_RULES['MIN_WORDS']} words "
                    "in the title."
                ),
                penalty=TITLE_RULES["PENALTIES"]["few_words"],
                evidence={"word_count": count}
            )

        elif count > TITLE_RULES["MAX_WORDS"]:

            self.penalize(
                code="TITLE_MANY_WORDS",
                issue="Title has too many words.",
                recommendation=(
                    f"Keep the title under {TITLE_RULES['MAX_WORDS']} words."
                ),
                penalty=TITLE_RULES["PENALTIES"]["many_words"],
                evidence={"word_count": count}
            )

    # --------------------------------------------------
    # Rule: Pixel Width
    # --------------------------------------------------

    def _check_pixel_width(self, metrics):

        width = metrics["pixel_width"]

        if width > TITLE_RULES["MAX_PIXEL_WIDTH"]:

            self.penalize(
                code="TITLE_PIXEL_TOO_WIDE",
                issue="Title will be truncated in Google search results.",
                recommendation="Shorten the title to fit within ~580px.",
                penalty=TITLE_RULES["PENALTIES"]["pixel"],
                evidence={
                    "pixel_width": width,
                    "max_pixel_width": TITLE_RULES["MAX_PIXEL_WIDTH"]
                }
            )

    # --------------------------------------------------
    # Rule: Duplicate Words / Keyword Stuffing
    # --------------------------------------------------

    def _check_duplicate_words(self, metrics):

        ratio = metrics["duplicate_ratio"]

        if ratio > TITLE_RULES["MAX_DUPLICATE_RATIO"]:

            self.penalize(
                code="TITLE_DUPLICATE_WORDS",
                issue="Title contains excessive repeated words.",
                recommendation=(
                    "Avoid repeating the same word multiple times "
                    "in the title (keyword stuffing)."
                ),
                penalty=TITLE_RULES["PENALTIES"]["duplicates"],
                evidence={"duplicate_ratio": round(ratio, 2)}
            )

    # --------------------------------------------------
    # Rule: Separator Usage
    # --------------------------------------------------

    def _check_separator(self, metrics):

        if metrics["has_separator"]:
            return

        if metrics["character_length"] >= TITLE_RULES["LONG_TITLE_WITHOUT_SEPARATOR"]:

            self.penalize(
                code="TITLE_NO_SEPARATOR",
                issue="Long title has no separator to isolate the brand name.",
                recommendation=(
                    "Use a separator such as '|' or '-' to "
                    "separate the primary topic from the brand name."
                ),
                penalty=TITLE_RULES["PENALTIES"]["separator"],
                evidence={"has_separator": False}
            )

    # --------------------------------------------------
    # Rule: Generic Title
    # --------------------------------------------------

    def _is_generic(self, title: str) -> bool:

        normalized = title.strip().lower()

        return normalized in TITLE_RULES["GENERIC_TITLES"]

    def _check_generic(self, metrics):

        if not metrics["is_generic"]:
            return

        self.penalize(
            code="TITLE_GENERIC",
            issue="Title is generic and does not describe the page.",
            recommendation="Replace with a unique, descriptive title.",
            penalty=TITLE_RULES["PENALTIES"]["generic"],
            evidence={"title": metrics["title"]}
        )

    # --------------------------------------------------
    # Rule: Capitalization
    # --------------------------------------------------

    def _capitalization_style(self, title: str) -> str:

        letters = [c for c in title if c.isalpha()]

        if not letters:
            return "unknown"

        if title.isupper():
            return "all_caps"

        if title.islower():
            return "all_lower"

        return "mixed_case"

    def _check_capitalization(self, metrics):

        style = metrics["capitalization"]

        if style == "all_caps":

            self.penalize(
                code="TITLE_ALL_CAPS",
                issue="Title is written in all caps.",
                recommendation="Use standard title case instead of all caps.",
                penalty=TITLE_RULES["PENALTIES"]["all_caps"],
                evidence={"capitalization": style}
            )

        elif style == "all_lower":

            self.penalize(
                code="TITLE_ALL_LOWERCASE",
                issue="Title is written entirely in lowercase.",
                recommendation="Capitalize the title using title case.",
                penalty=TITLE_RULES["PENALTIES"]["all_lower"],
                evidence={"capitalization": style}
            )

    # --------------------------------------------------
    # Rule: Spam Detection
    # --------------------------------------------------

    def _spam_score(self, title: str) -> int:

        lowered = title.lower()

        score = 0

        for phrase in TITLE_RULES["SPAM_WORDS"]:

            if phrase in lowered:
                score += 1

        if title.count("!") > 1:
            score += 1

        if title.count("?") > 1:
            score += 1

        return score

    def _check_spam(self, metrics):

        if metrics["spam_score"] == 0:
            return

        self.penalize(
            code="TITLE_SPAM_PATTERN",
            issue="Title contains spammy or clickbait patterns.",
            recommendation=(
                "Remove promotional/spam phrasing and excessive punctuation."
            ),
            penalty=TITLE_RULES["PENALTIES"]["spam"],
            evidence={"spam_score": metrics["spam_score"]}
        )

    # --------------------------------------------------
    # Rule: Readability
    # --------------------------------------------------

    def _readability_score(self, title: str):

        if not title or textstat is None:
            return None

        if len(title) < TITLE_RULES["MIN_LENGTH_FOR_READABILITY"]:
            return None

        try:
            return round(textstat.flesch_reading_ease(title), 2)
        except Exception:
            return None

    def _check_readability(self, metrics):

        score = metrics["readability_score"]

        if score is None:
            return

        if score < TITLE_RULES["READABILITY_FLOOR"]:

            self.penalize(
                code="TITLE_HARD_TO_READ",
                issue="Title is difficult to read.",
                recommendation="Simplify wording for better readability.",
                penalty=TITLE_RULES["PENALTIES"]["readability"],
                evidence={"readability_score": score}
            )

    # --------------------------------------------------
    # Informational: Brand Position
    # --------------------------------------------------

    def _brand_segment(self, title: str):

        if not TitleUtils.has_separator(title):
            return None

        for sep in TitleUtils.SEPARATORS:

            if sep in title:

                segments = [s.strip() for s in title.split(sep) if s.strip()]

                if len(segments) >= 2:

                    return {
                        "brand_candidate": segments[-1],
                        "topic_candidate": " ".join(segments[:-1])
                    }

        return None

    # --------------------------------------------------
    # Informational + Rule: Keyword Position
    # --------------------------------------------------

    def _keyword_overlap(self, title: str, h1: str):

        title_words = TitleUtils.words(title)

        h1_words = [w for w in TitleUtils.words(h1) if len(w) >= 4]

        shared = [w for w in h1_words if w in title_words]

        position = None

        if shared and title_words:

            first_index = min(
                title_words.index(w) for w in shared if w in title_words
            )

            half = max(len(title_words) // 2, 1)

            position = "front_half" if first_index < half else "back_half"

        return {
            "shared_keywords": shared,
            "position": position
        }

    def _check_keyword_position(self, metrics):

        overlap = metrics["keyword_overlap"]

        if not overlap["shared_keywords"]:
            return

        if overlap["position"] == "back_half":

            self.penalize(
                code="TITLE_KEYWORD_POSITION",
                issue="Primary keyword appears too late in the title.",
                recommendation=(
                    "Move the main topic/keyword closer to the "
                    "beginning of the title."
                ),
                penalty=TITLE_RULES["PENALTIES"]["keyword_position"],
                evidence=overlap
            )

    # --------------------------------------------------
    # Informational: CTR Signals
    # --------------------------------------------------

    def _ctr_signals(self, title: str) -> dict:

        lowered = title.lower()

        has_number = bool(re.search(r"\d", title))

        has_brackets = bool(re.search(r"[\[\(].*?[\]\)]", title))

        has_question = "?" in title

        power_words = [
            w for w in TITLE_RULES["POWER_WORDS"]
            if w in lowered
        ]

        signal_count = sum([
            has_number,
            has_brackets,
            has_question,
            bool(power_words)
        ])

        return {
            "has_number": has_number,
            "has_brackets": has_brackets,
            "has_question": has_question,
            "power_words": power_words,
            "ctr_signal_count": signal_count
        }
