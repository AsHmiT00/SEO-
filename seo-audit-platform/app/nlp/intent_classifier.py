"""
Module: intent_classifier.py

Purpose:
Classify page search intent.
"""

import re


class IntentClassifier:

    def __init__(self):

        self.transactional = {

            "buy",
            "book",
            "booking",
            "reserve",
            "purchase",
            "ticket",
            "tickets",
            "price",
            "prices",
            "fare",
            "cheap",
            "discount",
            "deal",
            "offer"

        }

        self.commercial = {

            "best",
            "top",
            "review",
            "reviews",
            "vs",
            "compare",
            "comparison",
            "rating"

        }

        self.informational = {

            "what",
            "how",
            "guide",
            "tutorial",
            "tips",
            "learn",
            "information",
            "visa",
            "airport"

        }

        self.navigational = {

            "login",
            "contact",
            "about",
            "home",
            "support"

        }

    # --------------------------------------------------------

    def tokenize(self, text):

        return re.findall(r"\b[a-zA-Z]+\b", text.lower())

    # --------------------------------------------------------

    def score(self, tokens):

        scores = {

            "Transactional": 0,

            "Commercial": 0,

            "Informational": 0,

            "Navigational": 0

        }

        for token in tokens:

            if token in self.transactional:

                scores["Transactional"] += 1

            if token in self.commercial:

                scores["Commercial"] += 1

            if token in self.informational:

                scores["Informational"] += 1

            if token in self.navigational:

                scores["Navigational"] += 1

        return scores

    # --------------------------------------------------------

    def classify(self, text):

        tokens = self.tokenize(text)

        scores = self.score(tokens)

        intent = max(

            scores,

            key=scores.get

        )

        confidence = 0

        total = sum(scores.values())

        if total > 0:

            confidence = round(

                scores[intent] / total,

                2

            )

        return {

            "intent": intent,

            "confidence": confidence,

            "scores": scores

        }