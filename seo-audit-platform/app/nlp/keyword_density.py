"""
Module: keyword_density.py

Purpose:
Calculate keyword density.
"""

from collections import Counter
from typing import List


class KeywordDensity:

    def __init__(self):

        pass

    # -----------------------------------------------------

    def frequency(self, tokens: List[str]):

        return Counter(tokens)

    # -----------------------------------------------------

    def density(self, tokens: List[str]):

        total_words = len(tokens)

        if total_words == 0:
            return {}

        freq = self.frequency(tokens)

        density = {}

        for word, count in freq.items():

            density[word] = {

                "count": count,

                "density": round(

                    (count / total_words) * 100,

                    2

                )

            }

        return density

    # -----------------------------------------------------

    def top_keywords(

        self,

        tokens: List[str],

        top_k: int = 20

    ):

        density = self.density(tokens)

        return dict(

            sorted(

                density.items(),

                key=lambda x: x[1]["count"],

                reverse=True

            )[:top_k]

        )

    # -----------------------------------------------------

    def stuffing_risk(

        self,

        density

    ):

        stuffing = []

        warning = []

        safe = []

        for keyword, values in density.items():

            d = values["density"]

            if d >= 5:

                stuffing.append(keyword)

            elif d >= 3:

                warning.append(keyword)

            else:

                safe.append(keyword)

        return {

            "safe": safe,

            "warning": warning,

            "stuffing": stuffing

        }

    # -----------------------------------------------------

    def extract(

        self,

        tokens: List[str],

        top_k: int = 20

    ):

        density = self.top_keywords(

            tokens,

            top_k

        )

        return {

            "keywords": density,

            "risk": self.stuffing_risk(density)

        }