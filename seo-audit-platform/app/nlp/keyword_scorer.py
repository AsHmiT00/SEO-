"""
Module: keyword_scorer.py

Purpose:
Combine scores from multiple keyword extraction methods.
"""

from collections import defaultdict
from typing import Dict, List


class KeywordScorer:

    def __init__(self):

        pass

    # -----------------------------------------------------

    def normalize(self, scores: Dict[str, float]) -> Dict[str, float]:

        if not scores:
            return {}

        maximum = max(scores.values())

        if maximum == 0:
            return scores

        return {

            key: round(value / maximum, 4)

            for key, value in scores.items()

        }

    # -----------------------------------------------------

    def merge_frequency(

        self,

        density_keywords

    ):

        scores = {}

        for keyword, value in density_keywords.items():

            scores[keyword] = value["density"]

        return self.normalize(scores)

    # -----------------------------------------------------

    def merge_keybert(

        self,

        keybert_keywords

    ):

        scores = {}

        for keyword, score in keybert_keywords:

            scores[keyword] = score

        return self.normalize(scores)

    # -----------------------------------------------------

    def merge_tfidf(

        self,

        tfidf_keywords

    ):

        return self.normalize(tfidf_keywords)

    # -----------------------------------------------------

    def combine(

        self,

        frequency=None,

        keybert=None,

        tfidf=None,

        weights=None

    ):

        if weights is None:

            weights = {

                "frequency": 0.30,

                "keybert": 0.40,

                "tfidf": 0.30

            }

        frequency = frequency or {}

        keybert = keybert or {}

        tfidf = tfidf or {}

        final_scores = defaultdict(float)

        # -----------------------

        frequency = self.merge_frequency(

            frequency

        )

        keybert = self.merge_keybert(

            keybert

        )

        tfidf = self.merge_tfidf(

            tfidf

        )

        # -----------------------

        for keyword, score in frequency.items():

            final_scores[keyword] += (

                score *

                weights["frequency"]

            )

        for keyword, score in keybert.items():

            final_scores[keyword] += (

                score *

                weights["keybert"]

            )

        for keyword, score in tfidf.items():

            final_scores[keyword] += (

                score *

                weights["tfidf"]

            )

        return dict(

            sorted(

                final_scores.items(),

                key=lambda x: x[1],

                reverse=True

            )

        )

    # -----------------------------------------------------

    def top_keywords(

        self,

        scores,

        top_k=20

    ):

        return list(

            scores.items()

        )[:top_k]