"""
Custom stopwords.

These words are ignored during keyword extraction.
"""

from nltk.corpus import stopwords

CUSTOM_STOPWORDS = set(

    stopwords.words("english")

)

CUSTOM_STOPWORDS.update({

    "flight",

    "flights",

    "book",

    "booking",

    "search",

    "click",

    "home",

    "page",

    "website",

    "travel"

})