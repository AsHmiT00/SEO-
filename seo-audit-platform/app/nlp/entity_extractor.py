"""
Module: entity_extractor.py

Purpose:
Extract Named Entities using spaCy.
"""

from collections import defaultdict

from app.nlp.model_manager import ModelManager


class EntityExtractor:

    def __init__(self):

        self.nlp = ModelManager().get_spacy()

    # -----------------------------------------------------

    def extract(self, text: str):

        doc = self.nlp(text)

        entities = defaultdict(list)

        for ent in doc.ents:

            value = ent.text.strip()

            if value not in entities[ent.label_]:

                entities[ent.label_].append(value)

        return dict(entities)

    # -----------------------------------------------------

    def entity_summary(self, entities):

        summary = {}

        for label, values in entities.items():

            summary[label] = {

                "count": len(values),

                "values": values

            }

        return summary

    # -----------------------------------------------------

    def extract_all(self, text: str):

        entities = self.extract(text)

        return {

            "entities": entities,

            "summary": self.entity_summary(entities)

        }