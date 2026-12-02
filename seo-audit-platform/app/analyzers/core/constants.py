TITLE_RULES = {

    "MIN_LENGTH": 30,

    "MAX_LENGTH": 60,

    "MIN_WORDS": 4,

    "MAX_WORDS": 10,

    "MAX_PIXEL_WIDTH": 580,

    "MAX_DUPLICATE_RATIO": 0.40,

    "READABILITY_FLOOR": 30,

    "MIN_LENGTH_FOR_READABILITY": 15,

    "LONG_TITLE_WITHOUT_SEPARATOR": 40,

    "GENERIC_TITLES": {
        "home",
        "untitled",
        "untitled page",
        "untitled document",
        "new page",
        "document",
        "index",
        "welcome",
        "welcome to our website",
        "home page",
        "default page",
        "my website",
        "test",
        "test page"
    },

    "SPAM_WORDS": {
        "buy now",
        "click here",
        "act now",
        "free free free",
        "100% free",
        "best price guaranteed",
        "limited time",
        "!!!",
        "$$$"
    },

    "POWER_WORDS": {
        "best",
        "guide",
        "ultimate",
        "top",
        "review",
        "how",
        "why",
        "proven",
        "essential",
        "complete",
        "free",
        "new",
        "easy",
        "fast",
        "exclusive"
    },

    "PENALTIES": {

        "missing": 100,

        "short": 15,

        "long": 10,

        "few_words": 8,

        "many_words": 5,

        "pixel": 10,

        "duplicates": 8,

        "separator": 3,

        "generic": 15,

        "all_caps": 10,

        "all_lower": 5,

        "spam": 15,

        "readability": 5,

        "keyword_position": 5

    }

}

# =========================================================
# Meta Description Rules
# =========================================================

META_RULES = {

    "MIN_LENGTH": 120,

    "MAX_LENGTH": 160,

    "MAX_PIXEL_WIDTH": 920,

    "MAX_DUPLICATE_RATIO": 0.40,

    "CTA_WORDS": {
        "learn more", "discover", "find out", "get started",
        "book now", "shop now", "read more", "explore",
        "contact us", "sign up", "try", "download", "see how"
    },

    "GENERIC_DESCRIPTIONS": {
        "", "welcome to our website", "default meta description",
        "this is a description", "no description available"
    },

    "PENALTIES": {

        "missing": 40,

        "short": 20,

        "long": 20,

        "pixel": 10,

        "duplicates": 8,

        "generic": 15,

        "no_cta": 5,

        "no_keyword_overlap": 5

    }

}

# =========================================================
# Heading Structure Rules
# =========================================================

HEADING_RULES = {

    "H1_MIN_LENGTH": 20,

    "H1_MAX_LENGTH": 70,

    "H2_MIN_LENGTH": 10,

    "H2_MAX_LENGTH": 100,

    "MIN_H2_COUNT": 1,

    "H2_READABILITY_FLOOR": 40,

    "PENALTIES": {

        "h1_missing": 40,

        "h1_multiple": 20,

        "h1_empty": 20,

        "h1_short": 10,

        "h1_long": 10,

        "h2_missing": 10,

        "h2_empty": 10,

        "h2_duplicate": 10,

        "h3_empty": 5,

        "hierarchy_skip": 10,

        "keyword_missing_h1": 5,

        "low_semantic_quality": 5

    }

}

# =========================================================
# Image Rules
# =========================================================

IMAGE_RULES = {

    "GENERIC_ALT": {
        "image", "photo", "picture", "img", "logo", "banner",
        "graphic", "photograph", "untitled"
    },

    "MODERN_FORMATS": {"webp", "avif"},

    "LEGACY_FORMATS": {"jpg", "jpeg", "png", "gif", "bmp"},

    "MIN_FILENAME_LENGTH": 5,

    "LAZY_LOAD_IMAGE_THRESHOLD": 3,

    "MAX_REASONABLE_DIMENSION": 2500,

    "PENALTIES": {

        "no_images": 20,

        "missing_alt": 2,
        "missing_alt_cap": 25,

        "empty_alt": 1,
        "empty_alt_cap": 15,

        "generic_alt": 1,
        "generic_alt_cap": 10,

        "duplicate_alt": 10,

        "missing_width": 5,

        "missing_height": 5,

        "bad_filename": 5,

        "no_lazy_loading": 10,

        "broken_image": 2,
        "broken_image_cap": 20,

        "legacy_format": 5,

        "oversized_dimension": 5

    }

}

# =========================================================
# Link Rules
# =========================================================

LINK_RULES = {

    "MIN_INTERNAL_LINKS": 5,

    "GENERIC_ANCHORS": {
        "click here", "here", "read more", "learn more",
        "more", "link", "visit", "this page", "more info"
    },

    "MAX_DUPLICATE_ANCHOR_RATIO": 0.30,

    "PENALTIES": {

        "no_links": 40,

        "few_internal": 10,

        "no_external": 5,

        "empty_anchor": 1,
        "empty_anchor_cap": 10,

        "generic_anchor": 1,
        "generic_anchor_cap": 10,

        "non_https": 1,
        "non_https_cap": 10,

        "duplicate_links": 5,

        "duplicate_anchor": 5,

        "orphan_risk": 5,

        "low_anchor_diversity": 5

    }

}

# =========================================================
# Content Rules
# =========================================================

CONTENT_RULES = {

    "MIN_WORDS": 300,

    "GOOD_WORDS": 1000,

    "MIN_PARAGRAPHS": 3,

    "MAX_AVERAGE_SENTENCE_LENGTH": 25,

    "READABILITY_FLOOR": 50,

    "DUPLICATE_PARAGRAPH_RATIO": 0.20,

    "MIN_SENTENCE_WORDS_FOR_DEDUP": 8,

    "PENALTIES": {

        "thin_content": 30,

        "shallow_content": 10,

        "few_paragraphs": 5,

        "no_lists": 5,

        "no_tables": 3,

        "no_cta": 5,

        "hard_to_read": 10,

        "long_sentences": 5,

        "no_forms": 2,

        "duplicate_paragraphs": 10,

        "low_eeat": 5

    }

}

# =========================================================
# Schema Rules
# =========================================================

SCHEMA_RULES = {

    "IMPORTANT_SCHEMAS": {
        "Organization",
        "Article",
        "BreadcrumbList",
        "FAQPage",
        "WebSite",
        "Product",
        "LocalBusiness"
    },

    "PENALTIES": {

        "missing_schema": 40,

        "invalid_schema": 10,

        "single_schema_type": 5,

        "missing_breadcrumb": 5,

        "missing_organization": 5,

        "low_coverage": 5

    }

}

# =========================================================
# Keyword Rules
# =========================================================

KEYWORD_RULES = {

    "MIN_RANKED_KEYWORDS": 5,

    "MIN_TOPICS": 3,

    "STUFFING_DENSITY_THRESHOLD": 5.0,

    "PENALTIES": {

        "no_content": 100,

        "few_keywords": 10,

        "stuffing": 10,

        "no_entities": 5,

        "limited_topics": 5,

        "no_primary_keyword": 10

    }

}

# =========================================================
# Meta / Technical Head Tag Rules
# (canonical, robots, viewport, language, charset, social tags)
# =========================================================

TECHNICAL_RULES = {

    "REQUIRED_OG_TAGS": {"og:title", "og:description", "og:image"},

    "REQUIRED_TWITTER_TAGS": {"twitter:card"},

    "PENALTIES": {

        "noindex": 60,

        "nofollow_robots": 15,

        "canonical_missing": 10,

        "canonical_mismatch": 8,

        "canonical_cross_domain": 15,

        "viewport_missing": 15,

        "lang_missing": 5,

        "charset_missing": 5,

        "og_tag_missing": 4,
        "og_tag_missing_cap": 12,

        "twitter_tag_missing": 3,
        "twitter_tag_missing_cap": 6

    }

}
