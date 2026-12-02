"""
Module: content_analyzer.py

Purpose:
Production-grade Content Quality analyzer.

Pipeline:
analyze()
    -> collect_metrics()
    -> store_metrics()
    -> run_validations()
    -> build_result()
"""

import re

from app.analyzers.base_analyzer import BaseAnalyzer
from app.analyzers.core.constants import CONTENT_RULES

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult

try:
    import textstat
except ImportError:  # pragma: no cover
    textstat = None


class ContentAnalyzer(BaseAnalyzer):

    analyzer_name = "Content Analyzer"

    EEAT_SIGNAL_WORDS = {
        "author", "written by", "reviewed by", "expert", "certified",
        "experience", "source", "reference", "cited", "research",
        "study", "according to", "published"
    }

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

        text = page.text_content or ""

        reading_score = self._reading_score(text)
        reading_grade = self._reading_grade(text)

        metrics = {

            "word_count": page.word_count,
            "paragraphs": page.paragraph_count,
            "tables": page.table_count,
            "lists": page.list_count,
            "buttons": page.button_count,
            "forms": page.form_count,
            "sentences": page.sentences,
            "average_sentence_length": page.average_sentence_length,

            "reading_score": reading_score,
            "reading_grade": reading_grade,

            "eeat_signals": self._eeat_signal_count(text),

            "content_depth": self._content_depth(page),

            "duplicate_sentence_ratio": self._duplicate_sentence_ratio(text)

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

        self._check_word_count(metrics)

        self._check_paragraphs(metrics)

        self._check_lists(metrics)

        self._check_tables(metrics)

        self._check_cta(metrics)

        self._check_readability(metrics)

        self._check_sentence_length(metrics)

        self._check_forms(metrics)

        self._check_eeat(metrics)

        self._check_duplicate_sentences(metrics)

    # --------------------------------------------------
    # Rules
    # --------------------------------------------------

    def _check_word_count(self, metrics):

        word_count = metrics["word_count"]

        rules = CONTENT_RULES

        if word_count < rules["MIN_WORDS"]:

            self.penalize(
                code="CONTENT_THIN",
                issue="Thin content detected.",
                recommendation=f"Increase page content to at least {rules['MIN_WORDS']} words.",
                penalty=rules["PENALTIES"]["thin_content"],
                evidence={"word_count": word_count}
            )

        elif word_count < rules["GOOD_WORDS"]:

            self.penalize(
                code="CONTENT_SHALLOW",
                issue="Content could be expanded.",
                recommendation=f"Aim for {rules['GOOD_WORDS']}+ words on important pages.",
                penalty=rules["PENALTIES"]["shallow_content"],
                evidence={"word_count": word_count}
            )

    def _check_paragraphs(self, metrics):

        if metrics["paragraphs"] >= CONTENT_RULES["MIN_PARAGRAPHS"]:
            return

        self.penalize(
            code="CONTENT_FEW_PARAGRAPHS",
            issue="Very few paragraphs.",
            recommendation="Break content into smaller readable sections.",
            penalty=CONTENT_RULES["PENALTIES"]["few_paragraphs"],
            evidence={"paragraphs": metrics["paragraphs"]}
        )

    def _check_lists(self, metrics):

        if metrics["lists"] > 0:
            return

        self.penalize(
            code="CONTENT_NO_LISTS",
            issue="No lists detected.",
            recommendation="Use bullet or numbered lists where appropriate.",
            penalty=CONTENT_RULES["PENALTIES"]["no_lists"],
            evidence={}
        )

    def _check_tables(self, metrics):

        if metrics["tables"] > 0:
            return

        self.penalize(
            code="CONTENT_NO_TABLES",
            issue="No tables detected.",
            recommendation="Consider tables for structured information.",
            penalty=CONTENT_RULES["PENALTIES"]["no_tables"],
            evidence={}
        )

    def _check_cta(self, metrics):

        if metrics["buttons"] > 0:
            return

        self.penalize(
            code="CONTENT_NO_CTA",
            issue="No call-to-action buttons detected.",
            recommendation="Include clear CTAs.",
            penalty=CONTENT_RULES["PENALTIES"]["no_cta"],
            evidence={}
        )

    def _check_readability(self, metrics):

        score = metrics["reading_score"]

        if score is None:
            return

        if score < CONTENT_RULES["READABILITY_FLOOR"]:

            self.penalize(
                code="CONTENT_HARD_TO_READ",
                issue="Content is difficult to read.",
                recommendation="Simplify sentence structure and vocabulary.",
                penalty=CONTENT_RULES["PENALTIES"]["hard_to_read"],
                evidence={"reading_score": score}
            )

    def _check_sentence_length(self, metrics):

        if metrics["average_sentence_length"] <= CONTENT_RULES["MAX_AVERAGE_SENTENCE_LENGTH"]:
            return

        self.penalize(
            code="CONTENT_LONG_SENTENCES",
            issue="Average sentence length is high.",
            recommendation="Shorten long sentences for readability.",
            penalty=CONTENT_RULES["PENALTIES"]["long_sentences"],
            evidence={"average_sentence_length": metrics["average_sentence_length"]}
        )

    def _check_forms(self, metrics):

        if metrics["forms"] > 0:
            return

        self.penalize(
            code="CONTENT_NO_FORMS",
            issue="No forms detected.",
            recommendation="Consider lead generation forms where appropriate.",
            penalty=CONTENT_RULES["PENALTIES"]["no_forms"],
            evidence={}
        )

    def _check_eeat(self, metrics):

        if metrics["eeat_signals"] > 0:
            return

        self.penalize(
            code="CONTENT_LOW_EEAT",
            issue="No experience/expertise/authority/trust (E-E-A-T) signals detected.",
            recommendation=(
                "Add author bylines, citations, or credentials to "
                "strengthen E-E-A-T signals."
            ),
            penalty=CONTENT_RULES["PENALTIES"]["low_eeat"],
            evidence={}
        )

    # --------------------------------------------------
    # Informational Helpers
    # --------------------------------------------------

    def _reading_score(self, text: str):

        if not text.strip() or textstat is None:
            return None

        try:
            return round(textstat.flesch_reading_ease(text), 2)
        except Exception:
            return None

    def _reading_grade(self, text: str):

        if not text.strip() or textstat is None:
            return None

        try:
            return round(textstat.flesch_kincaid_grade(text), 2)
        except Exception:
            return None

    def _eeat_signal_count(self, text: str) -> int:

        lowered = text.lower()

        return sum(
            1
            for signal in self.EEAT_SIGNAL_WORDS
            if signal in lowered
        )

    def _duplicate_sentence_ratio(self, text: str) -> float:
        """
        Approximates duplicate/boilerplate content by measuring how many
        substantial sentences (>= MIN_SENTENCE_WORDS_FOR_DEDUP words)
        repeat verbatim within the page.
        """

        if not text.strip():
            return 0.0

        raw_sentences = re.split(r"(?<=[.!?])\s+", text.strip())

        min_words = CONTENT_RULES["MIN_SENTENCE_WORDS_FOR_DEDUP"]

        substantial = [
            s.strip().lower()
            for s in raw_sentences
            if len(s.split()) >= min_words
        ]

        if not substantial:
            return 0.0

        duplicate_count = len(substantial) - len(set(substantial))

        return round(duplicate_count / len(substantial), 2)

    def _check_duplicate_sentences(self, metrics):

        ratio = metrics["duplicate_sentence_ratio"]

        if ratio <= CONTENT_RULES["DUPLICATE_PARAGRAPH_RATIO"]:
            return

        self.penalize(
            code="CONTENT_DUPLICATE_SENTENCES",
            issue="Significant repeated/boilerplate sentences detected in the content.",
            recommendation="Reduce repeated sentences and write unique content per section.",
            penalty=CONTENT_RULES["PENALTIES"]["duplicate_paragraphs"],
            evidence={"duplicate_sentence_ratio": ratio}
        )

    def _content_depth(self, page: ParsedPage) -> str:

        word_count = page.word_count

        if word_count >= CONTENT_RULES["GOOD_WORDS"]:
            return "deep"

        if word_count >= CONTENT_RULES["MIN_WORDS"]:
            return "moderate"

        return "thin"
