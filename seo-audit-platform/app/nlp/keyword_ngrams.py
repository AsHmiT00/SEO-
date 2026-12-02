"""
Module: keyword_ngrams.py

Purpose:
Extract bigrams and trigrams from cleaned tokens.
"""

from collections import Counter
from typing import List, Dict


class KeywordNGrams:

    def __init__(self):

        pass

    # -----------------------------------------------------

    def generate_ngrams(
        self,
        tokens: List[str],
        n: int
    ) -> List[str]:

        if len(tokens) < n:
            return []

        return [

            " ".join(tokens[i:i+n])

            for i in range(len(tokens) - n + 1)

        ]

    # -----------------------------------------------------

    def count_ngrams(
        self,
        tokens: List[str],
        n: int
    ) -> Dict[str, int]:

        ngrams = self.generate_ngrams(tokens, n)

        return dict(

            Counter(ngrams)

        )

    # -----------------------------------------------------

    def top_ngrams(
        self,
        tokens: List[str],
        n: int,
        top_k: int = 20
    ):

        counts = self.count_ngrams(tokens, n)

        return sorted(

            counts.items(),

            key=lambda x: x[1],

            reverse=True

        )[:top_k]

    # -----------------------------------------------------

    def bigrams(
        self,
        tokens: List[str],
        top_k: int = 20
    ):

        return self.top_ngrams(

            tokens,

            n=2,

            top_k=top_k

        )

    # -----------------------------------------------------

    def trigrams(
        self,
        tokens: List[str],
        top_k: int = 20
    ):

        return self.top_ngrams(

            tokens,

            n=3,

            top_k=top_k

        )

    # -----------------------------------------------------

    def extract(
        self,
        tokens: List[str],
        top_k: int = 20
    ):

        return {

            "bigrams": self.bigrams(

                tokens,

                top_k

            ),

            "trigrams": self.trigrams(

                tokens,

                top_k

            )

        }