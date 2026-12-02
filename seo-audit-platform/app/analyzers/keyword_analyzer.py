"""
Module: keyword_analyzer.py

Purpose:
Production-grade Keyword/NLP analyzer.

This analyzer orchestrates the existing NLP pipeline
(KeywordExtractor, EntityExtractor, TopicModel, IntentClassifier).
It does not reimplement NLP logic -- only interprets and validates
the structured output those components already produce.

Pipeline:
analyze()
    -> collect_metrics()
    -> store_metrics()
    -> run_validations()
    -> build_result()
"""

from app.analyzers.base_analyzer import BaseAnalyzer
from app.analyzers.core.constants import KEYWORD_RULES

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult

from app.nlp.keyword_extractor import KeywordExtractor
from app.nlp.entity_extractor import EntityExtractor
from app.nlp.topic_model import TopicModel
from app.nlp.intent_classifier import IntentClassifier


class KeywordAnalyzer(BaseAnalyzer):

    analyzer_name = "Keyword Analyzer"

    def __init__(self):

        super().__init__()

        self.extractor = KeywordExtractor()
        self.entity = EntityExtractor()
        self.topic = TopicModel()
        self.intent = IntentClassifier()

    # --------------------------------------------------
    # Entry Point
    # --------------------------------------------------

    def analyze(
        self,
        page: ParsedPage
    ) -> AnalyzerResult:

        self.reset()

        text = (page.text_content or "").strip()

        if not text:

            self._check_no_content()

            return self.build_result()

        metrics = self._collect_metrics(text, page)

        self._store_metrics(metrics)

        self._run_validations(metrics)

        return self.build_result()

    # --------------------------------------------------
    # No Content Shortcut
    # --------------------------------------------------

    def _check_no_content(self):

        self.penalize(
            code="KEYWORD_NO_CONTENT",
            issue="No text found.",
            recommendation="Page should contain readable content.",
            penalty=KEYWORD_RULES["PENALTIES"]["no_content"],
            evidence={}
        )

    # --------------------------------------------------
    # Metrics Collection
    # --------------------------------------------------

    def _collect_metrics(self, text: str, page: ParsedPage) -> dict:

        keywords = self.extractor.extract(text)
        entities = self.entity.extract_all(text)
        topics = self.topic.extract(text)
        intent = self.intent.classify(text)

        ranked = keywords["ranked_keywords"]
        density = keywords["keyword_density"]["keywords"]
        stuffing_keywords = keywords["keyword_density"]["risk"]["stuffing"]

        title_keyword_alignment = self._title_alignment(
            keywords.get("primary_keyword", ""),
            page.title or ""
        )

        metrics = {

            "primary_keyword": keywords["primary_keyword"],
            "secondary_keywords": keywords["secondary_keywords"],
            "ranked_keywords": ranked,

            "keyword_density": density,
            "stuffing_keywords": stuffing_keywords,

            "bigrams": keywords["bigrams"],
            "trigrams": keywords["trigrams"],

            "entities": entities["entities"],
            "entity_summary": entities["summary"],

            "topics": topics["topics"],

            "search_intent": intent,

            "title_keyword_alignment": title_keyword_alignment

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

        self._check_primary_keyword(metrics)

        self._check_keyword_count(metrics)

        self._check_stuffing(metrics)

        self._check_entities(metrics)

        self._check_topics(metrics)

    # --------------------------------------------------
    # Rules
    # --------------------------------------------------

    def _check_primary_keyword(self, metrics):

        if metrics["primary_keyword"]:
            return

        self.penalize(
            code="KEYWORD_NO_PRIMARY",
            issue="No clear primary keyword could be identified.",
            recommendation="Focus the page content around a single primary keyword or topic.",
            penalty=KEYWORD_RULES["PENALTIES"]["no_primary_keyword"],
            evidence={}
        )

    def _check_keyword_count(self, metrics):

        if len(metrics["ranked_keywords"]) >= KEYWORD_RULES["MIN_RANKED_KEYWORDS"]:
            return

        self.penalize(
            code="KEYWORD_FEW_DETECTED",
            issue="Very few keywords detected.",
            recommendation="Increase content depth to naturally cover more relevant keywords.",
            penalty=KEYWORD_RULES["PENALTIES"]["few_keywords"],
            evidence={"ranked_keyword_count": len(metrics["ranked_keywords"])}
        )

    def _check_stuffing(self, metrics):

        if not metrics["stuffing_keywords"]:
            return

        self.penalize(
            code="KEYWORD_STUFFING",
            issue="Possible keyword stuffing detected.",
            recommendation="Reduce repetition of high-density keywords.",
            penalty=KEYWORD_RULES["PENALTIES"]["stuffing"],
            evidence={"stuffing_keywords": metrics["stuffing_keywords"]}
        )

    def _check_entities(self, metrics):

        if metrics["entities"]:
            return

        self.penalize(
            code="KEYWORD_NO_ENTITIES",
            issue="No named entities detected.",
            recommendation="Mention relevant locations, brands, or organizations.",
            penalty=KEYWORD_RULES["PENALTIES"]["no_entities"],
            evidence={}
        )

    def _check_topics(self, metrics):

        if len(metrics["topics"]) >= KEYWORD_RULES["MIN_TOPICS"]:
            return

        self.penalize(
            code="KEYWORD_LIMITED_TOPICS",
            issue="Limited topical coverage.",
            recommendation="Expand the page to include related topics and subtopics.",
            penalty=KEYWORD_RULES["PENALTIES"]["limited_topics"],
            evidence={"topic_count": len(metrics["topics"])}
        )

    # --------------------------------------------------
    # Informational Helpers
    # --------------------------------------------------

    def _title_alignment(self, primary_keyword: str, title: str) -> bool:

        if not primary_keyword or not title:
            return False

        return primary_keyword.lower() in title.lower()
