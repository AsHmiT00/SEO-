"""
Module: preprocessing.py

Purpose:
Clean and normalize text before NLP processing.
"""

import re

from app.nlp.model_manager import ModelManager
from app.nlp.stopwords import CUSTOM_STOPWORDS


class TextPreprocessor:

    def __init__(self):

        self.nlp = ModelManager().get_spacy()

    # --------------------------------------------------

    def remove_urls(self, text: str) -> str:

        return re.sub(r"http\S+|www\S+", " ", text)

    # --------------------------------------------------

    def remove_emails(self, text: str) -> str:

        return re.sub(r"\S+@\S+", " ", text)

    # --------------------------------------------------

    def remove_phone_numbers(self, text: str) -> str:

        return re.sub(r"\+?\d[\d\s\-()]{7,}", " ", text)

    # --------------------------------------------------

    def remove_special_characters(self, text: str) -> str:

        return re.sub(r"[^A-Za-z0-9\s]", " ", text)

    # --------------------------------------------------

    def normalize_whitespace(self, text: str) -> str:

        return re.sub(r"\s+", " ", text).strip()

    # --------------------------------------------------

    def lowercase(self, text: str) -> str:

        return text.lower()

    # --------------------------------------------------

    def tokenize(self, text: str):

        doc = self.nlp(text)

        return [

            token

            for token in doc

        ]

    # --------------------------------------------------

    def lemmatize(self, text: str):

        doc = self.nlp(text)

        words = []

        for token in doc:

            if token.is_space:
                continue

            lemma = token.lemma_.lower()

            if lemma in CUSTOM_STOPWORDS:
                continue

            if len(lemma) < 3:
                continue

            if token.is_punct:
                continue

            words.append(lemma)

        return words

    # --------------------------------------------------

    def preprocess(self, text: str):

        text = self.remove_urls(text)

        text = self.remove_emails(text)

        text = self.remove_phone_numbers(text)

        text = self.lowercase(text)

        text = self.remove_special_characters(text)

        text = self.normalize_whitespace(text)

        tokens = self.lemmatize(text)

        return {

            "clean_text": text,

            "tokens": tokens

        }