"""
Application Settings
"""

# ======================================================
# NLP Models
# ======================================================

SPACY_MODEL = "en_core_web_sm"

SENTENCE_MODEL = "all-MiniLM-L6-v2"

# ======================================================
# Keyword Extraction
# ======================================================

MAX_KEYWORDS = 20

MAX_NGRAM = 3

MIN_KEYWORD_LENGTH = 3

MIN_WORD_FREQUENCY = 2

# ======================================================
# Content Analysis
# ======================================================

MIN_CONTENT_WORDS = 300

GOOD_CONTENT_WORDS = 1000

READABILITY_THRESHOLD = 60

# ======================================================
# SEO
# ======================================================

TITLE_MIN = 30
TITLE_MAX = 60

META_MIN = 120
META_MAX = 160

H1_MIN = 20
H1_MAX = 70