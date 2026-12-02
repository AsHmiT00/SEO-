"""
Module: model_manager.py

Purpose:
Load and manage NLP/AI models used throughout the project.

Models are loaded only once and reused by all modules.
"""

from keybert import KeyBERT
from sentence_transformers import SentenceTransformer
import spacy

from app.config.settings import (
    SPACY_MODEL,
    SENTENCE_MODEL
)


class ModelManager:
    """
    Singleton Model Manager.

    Loads all heavy NLP models once.
    """

    _instance = None

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

            cls._instance._initialize()

        return cls._instance

    def _initialize(self):

        print("[NLP] Loading spaCy model...")

        self.spacy = spacy.load(
            SPACY_MODEL
        )

        print("[NLP] Loading SentenceTransformer...")

        self.embedding_model = SentenceTransformer(
            SENTENCE_MODEL
        )

        print("[NLP] Loading KeyBERT...")

        self.keybert = KeyBERT(
            model=self.embedding_model
        )

        print("[NLP] NLP models loaded successfully.")

    def get_spacy(self):

        return self.spacy

    def get_keybert(self):

        return self.keybert

    def get_embedding_model(self):

        return self.embedding_model