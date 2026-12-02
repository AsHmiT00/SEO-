"""
Module: topic_model.py

Purpose:
Extract high-level topics from content using
noun chunks + KeyBERT.
"""

from collections import Counter

from app.nlp.model_manager import ModelManager
from app.nlp.preprocessing import TextPreprocessor


class TopicModel:

    def __init__(self):

        self.nlp = ModelManager().get_spacy()

        self.keybert = ModelManager().get_keybert()

        self.preprocessor = TextPreprocessor()

    # -----------------------------------------------------

    def noun_chunks(self, text):

        doc = self.nlp(text)

        chunks = []

        for chunk in doc.noun_chunks:

            value = chunk.text.strip().lower()

            if len(value) < 3:
                continue

            chunks.append(value)

        return chunks

    # -----------------------------------------------------

    def keybert_topics(self, text):

        keywords = self.keybert.extract_keywords(

            text,

            keyphrase_ngram_range=(1, 3),

            stop_words="english",

            top_n=20

        )

        return [

            keyword

            for keyword, _ in keywords

        ]

    # -----------------------------------------------------

    def merge_topics(

        self,

        noun_chunks,

        keybert_topics

    ):

        counter = Counter()

        for topic in noun_chunks:

            counter[topic] += 1

        for topic in keybert_topics:

            counter[topic] += 2

        return sorted(

            counter.items(),

            key=lambda x: x[1],

            reverse=True

        )

    # -----------------------------------------------------

    def extract(

        self,

        text

    ):

        processed = self.preprocessor.preprocess(text)

        clean_text = processed["clean_text"]

        chunks = self.noun_chunks(clean_text)

        kb_topics = self.keybert_topics(clean_text)

        merged = self.merge_topics(

            chunks,

            kb_topics

        )

        return {

            "noun_chunks": chunks,

            "keybert_topics": kb_topics,

            "topics": merged[:20]

        }