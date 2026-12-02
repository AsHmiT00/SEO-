"""
Module: keyword_extractor.py

Purpose:
Extract high-quality keywords using multiple NLP techniques.
"""

from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer

from app.nlp.preprocessing import TextPreprocessor
from app.nlp.keyword_density import KeywordDensity
from app.nlp.keyword_ngrams import KeywordNGrams
from app.nlp.keyword_scorer import KeywordScorer
from app.nlp.model_manager import ModelManager

from app.config.settings import (
    MAX_KEYWORDS,
    MAX_NGRAM
)


class KeywordExtractor:

    def __init__(self):

        self.preprocessor = TextPreprocessor()

        self.density = KeywordDensity()

        self.ngrams = KeywordNGrams()

        self.scorer = KeywordScorer()

        self.keybert = ModelManager().get_keybert()

    # -----------------------------------------------------

    def extract_frequency(self, tokens):

        counter = Counter(tokens)

        return dict(counter)

    # -----------------------------------------------------

    def extract_tfidf(self, text):

        vectorizer = TfidfVectorizer(

            stop_words="english",

            ngram_range=(1, MAX_NGRAM),

            max_features=MAX_KEYWORDS

        )

        matrix = vectorizer.fit_transform([text])

        features = vectorizer.get_feature_names_out()

        scores = matrix.toarray()[0]

        return {

            feature: float(score)

            for feature, score in zip(features, scores)

        }

    # -----------------------------------------------------

    def extract_keybert(self, text):

        keywords = self.keybert.extract_keywords(

            text,

            keyphrase_ngram_range=(1, MAX_NGRAM),

            stop_words="english",

            top_n=MAX_KEYWORDS

        )

        return keywords

    # -----------------------------------------------------

    def extract(self, text):

        processed = self.preprocessor.preprocess(text)

        clean_text = processed["clean_text"]

        tokens = processed["tokens"]

        # ------------------------------------------

        frequency = self.density.extract(tokens)

        tfidf = self.extract_tfidf(clean_text)

        keybert = self.extract_keybert(clean_text)

        # ------------------------------------------

        scores = self.scorer.combine(

            frequency=frequency["keywords"],

            keybert=keybert,

            tfidf=tfidf

        )

        # ------------------------------------------

        ngrams = self.ngrams.extract(tokens)

        # ------------------------------------------

        ranked = self.scorer.top_keywords(

            scores,

            top_k=MAX_KEYWORDS

        )

        primary = ranked[0][0] if ranked else ""

        secondary = [

            k

            for k, _ in ranked[1:6]

        ]

        return {

            "primary_keyword": primary,

            "secondary_keywords": secondary,

            "ranked_keywords": ranked,

            "keyword_density": frequency,

            "bigrams": ngrams["bigrams"],

            "trigrams": ngrams["trigrams"],

            "tfidf": tfidf,

            "keybert": keybert

        }