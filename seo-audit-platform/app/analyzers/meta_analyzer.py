"""
Module: meta_analyzer.py

Purpose:
Production-grade Meta & Technical Head-Tag analyzer.

Covers both:
  1. Meta description quality (length, CTA, keyword overlap, readability)
  2. Technical indexability / social signals that real SEO audit tools
     (Semrush Site Audit, Ahrefs, Screaming Frog) always check:
       - meta robots (noindex / nofollow)
       - canonical tag correctness
       - viewport (mobile-friendliness)
       - declared language / charset
       - Open Graph + Twitter Card completeness

Pipeline:
analyze()
    -> collect_metrics()
    -> store_metrics()
    -> run_validations()
    -> build_result()
"""

from urllib.parse import urlparse

from app.analyzers.base_analyzer import BaseAnalyzer
from app.analyzers.core.constants import META_RULES
from app.analyzers.core.constants import TECHNICAL_RULES
from app.analyzers.core.title_utils import TitleUtils

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult

try:
    import textstat
except ImportError:  # pragma: no cover
    textstat = None


class MetaAnalyzer(BaseAnalyzer):

    analyzer_name = "Meta Analyzer"

    # --------------------------------------------------
    # Entry Point
    # --------------------------------------------------

    def analyze(
        self,
        page: ParsedPage
    ) -> AnalyzerResult:

        self.reset()

        metrics = self._collect_metrics(page)

        self._store_metrics(metrics)

        self._run_validations(metrics)

        return self.build_result()

    # --------------------------------------------------
    # Metrics Collection
    # --------------------------------------------------

    def _collect_metrics(self, page: ParsedPage) -> dict:

        meta = (page.meta_description or "").strip()
        title = (page.title or "").strip()

        words = TitleUtils.words(meta)
        title_words = set(w for w in TitleUtils.words(title) if len(w) >= 4)
        overlap = [w for w in title_words if w in words]

        metrics = {

            # --- Meta description ---
            "meta_description": meta,
            "exists": bool(meta),
            "character_length": len(meta),
            "word_count": len(words),
            "pixel_width": TitleUtils.estimate_pixel_width(meta),
            "duplicate_ratio": TitleUtils.duplicate_ratio(words),
            "is_generic": self._is_generic(meta),
            "has_cta": self._has_cta(meta),
            "keyword_overlap_with_title": overlap,
            "readability_score": self._readability_score(meta),

            # --- Indexability ---
            "meta_robots": (page.meta_robots or "").strip().lower(),
            "is_noindex": "noindex" in (page.meta_robots or "").lower(),
            "is_nofollow": "nofollow" in (page.meta_robots or "").lower(),

            # --- Canonical ---
            "canonical": (page.canonical or "").strip(),
            "canonical_analysis": self._analyze_canonical(page),

            # --- Mobile / rendering ---
            "viewport": (page.viewport or "").strip(),
            "has_viewport": bool((page.viewport or "").strip()),

            # --- Language / charset ---
            "language": (page.language or "").strip(),
            "has_language": bool((page.language or "").strip()),
            "charset": (page.charset or "").strip(),
            "has_charset": bool((page.charset or "").strip()),

            # --- Social tags ---
            "open_graph": page.open_graph or {},
            "missing_og_tags": sorted(
                TECHNICAL_RULES["REQUIRED_OG_TAGS"] - set((page.open_graph or {}).keys())
            ),
            "twitter_cards": page.twitter_cards or {},
            "missing_twitter_tags": sorted(
                TECHNICAL_RULES["REQUIRED_TWITTER_TAGS"] - set((page.twitter_cards or {}).keys())
            ),

        }

        return metrics

    # --------------------------------------------------
    # Store Metrics
    # --------------------------------------------------

    def _store_metrics(self, metrics: dict):

        for key, value in metrics.items():
            self.add_detail(key, value)

    # --------------------------------------------------
    # Validation Pipeline
    # --------------------------------------------------

    def _run_validations(self, metrics: dict):

        # Indexability checks run regardless of meta description state,
        # since a noindex tag is a critical failure on its own.
        self._check_robots(metrics)
        self._check_canonical(metrics)
        self._check_viewport(metrics)
        self._check_language(metrics)
        self._check_charset(metrics)
        self._check_open_graph(metrics)
        self._check_twitter_cards(metrics)

        self._check_exists(metrics)

        if not metrics["exists"]:
            return

        self._check_length(metrics)
        self._check_pixel_width(metrics)
        self._check_duplicate_words(metrics)
        self._check_generic(metrics)
        self._check_cta(metrics)
        self._check_keyword_overlap(metrics)

    # --------------------------------------------------
    # Rule: Meta Robots (noindex / nofollow)
    # --------------------------------------------------

    def _check_robots(self, metrics):

        penalties = TECHNICAL_RULES["PENALTIES"]

        if metrics["is_noindex"]:

            self.penalize(
                code="META_ROBOTS_NOINDEX",
                issue="Page is set to 'noindex' and will not appear in search results.",
                recommendation=(
                    "Remove the 'noindex' directive from the meta robots "
                    "tag unless this page is intentionally excluded from search."
                ),
                penalty=penalties["noindex"],
                evidence={"meta_robots": metrics["meta_robots"]}
            )

        if metrics["is_nofollow"]:

            self.penalize(
                code="META_ROBOTS_NOFOLLOW",
                issue="Page is set to 'nofollow', blocking link equity from outbound links.",
                recommendation="Remove 'nofollow' from meta robots unless intentional.",
                penalty=penalties["nofollow_robots"],
                evidence={"meta_robots": metrics["meta_robots"]}
            )

    # --------------------------------------------------
    # Rule: Canonical Tag
    # --------------------------------------------------

    def _analyze_canonical(self, page: ParsedPage) -> dict:

        canonical = (page.canonical or "").strip()
        url = (page.url or "").strip()

        if not canonical:
            return {"present": False, "self_referencing": None, "cross_domain": False}

        if not url:
            return {"present": True, "self_referencing": None, "cross_domain": False}

        canonical_parsed = urlparse(canonical)
        url_parsed = urlparse(url)

        cross_domain = (
            canonical_parsed.netloc != ""
            and url_parsed.netloc != ""
            and canonical_parsed.netloc != url_parsed.netloc
        )

        self_referencing = (
            canonical.rstrip("/") == url.rstrip("/")
        )

        return {
            "present": True,
            "self_referencing": self_referencing,
            "cross_domain": cross_domain
        }

    def _check_canonical(self, metrics):

        penalties = TECHNICAL_RULES["PENALTIES"]
        analysis = metrics["canonical_analysis"]

        if not analysis["present"]:

            self.penalize(
                code="CANONICAL_MISSING",
                issue="Missing canonical tag.",
                recommendation="Add a self-referencing canonical tag to prevent duplicate content issues.",
                penalty=penalties["canonical_missing"],
                evidence={}
            )

            return

        if analysis["cross_domain"]:

            self.penalize(
                code="CANONICAL_CROSS_DOMAIN",
                issue="Canonical tag points to a different domain.",
                recommendation="Verify this is intentional; otherwise fix the canonical URL.",
                penalty=penalties["canonical_cross_domain"],
                evidence={"canonical": metrics["canonical"]}
            )

        elif analysis["self_referencing"] is False:

            self.penalize(
                code="CANONICAL_MISMATCH",
                issue="Canonical tag does not point to the current page URL.",
                recommendation="Confirm the canonical target is correct for this page.",
                penalty=penalties["canonical_mismatch"],
                evidence={"canonical": metrics["canonical"]}
            )

    # --------------------------------------------------
    # Rule: Viewport (Mobile-Friendliness)
    # --------------------------------------------------

    def _check_viewport(self, metrics):

        if metrics["has_viewport"]:
            return

        self.penalize(
            code="VIEWPORT_MISSING",
            issue="Missing viewport meta tag.",
            recommendation=(
                "Add <meta name=\"viewport\" content=\"width=device-width, "
                "initial-scale=1\"> for mobile responsiveness."
            ),
            penalty=TECHNICAL_RULES["PENALTIES"]["viewport_missing"],
            evidence={}
        )

    # --------------------------------------------------
    # Rule: Language Declaration
    # --------------------------------------------------

    def _check_language(self, metrics):

        if metrics["has_language"]:
            return

        self.penalize(
            code="LANGUAGE_MISSING",
            issue="Missing declared page language (html lang attribute).",
            recommendation="Add an appropriate lang attribute to the <html> tag.",
            penalty=TECHNICAL_RULES["PENALTIES"]["lang_missing"],
            evidence={}
        )

    # --------------------------------------------------
    # Rule: Charset Declaration
    # --------------------------------------------------

    def _check_charset(self, metrics):

        if metrics["has_charset"]:
            return

        self.penalize(
            code="CHARSET_MISSING",
            issue="Missing character encoding declaration.",
            recommendation="Add <meta charset=\"UTF-8\"> near the top of <head>.",
            penalty=TECHNICAL_RULES["PENALTIES"]["charset_missing"],
            evidence={}
        )

    # --------------------------------------------------
    # Rule: Open Graph Tags
    # --------------------------------------------------

    def _check_open_graph(self, metrics):

        missing = metrics["missing_og_tags"]

        if not missing:
            return

        penalties = TECHNICAL_RULES["PENALTIES"]

        self.penalize(
            code="OG_TAGS_MISSING",
            issue=f"Missing Open Graph tags: {', '.join(missing)}.",
            recommendation="Add Open Graph tags for correct social share previews.",
            penalty=min(
                penalties["og_tag_missing_cap"],
                len(missing) * penalties["og_tag_missing"]
            ),
            evidence={"missing_og_tags": missing}
        )

    # --------------------------------------------------
    # Rule: Twitter Card Tags
    # --------------------------------------------------

    def _check_twitter_cards(self, metrics):

        missing = metrics["missing_twitter_tags"]

        if not missing:
            return

        penalties = TECHNICAL_RULES["PENALTIES"]

        self.penalize(
            code="TWITTER_TAGS_MISSING",
            issue=f"Missing Twitter Card tags: {', '.join(missing)}.",
            recommendation="Add Twitter Card meta tags for correct social previews on X/Twitter.",
            penalty=min(
                penalties["twitter_tag_missing_cap"],
                len(missing) * penalties["twitter_tag_missing"]
            ),
            evidence={"missing_twitter_tags": missing}
        )

    # --------------------------------------------------
    # Rule: Meta Description Existence
    # --------------------------------------------------

    def _check_exists(self, metrics):

        if metrics["exists"]:
            return

        self.penalize(
            code="META_MISSING",
            issue="Missing meta description.",
            recommendation="Add a unique, compelling meta description.",
            penalty=META_RULES["PENALTIES"]["missing"],
            evidence={"meta_description": ""}
        )

    # --------------------------------------------------
    # Rule: Character Length
    # --------------------------------------------------

    def _check_length(self, metrics):

        length = metrics["character_length"]

        if length < META_RULES["MIN_LENGTH"]:

            self.penalize(
                code="META_SHORT",
                issue="Meta description is too short.",
                recommendation="Increase meta description to 120-160 characters.",
                penalty=META_RULES["PENALTIES"]["short"],
                evidence={"current": length, "recommended": "120-160"}
            )

        elif length > META_RULES["MAX_LENGTH"]:

            self.penalize(
                code="META_LONG",
                issue="Meta description is too long.",
                recommendation="Keep meta description below 160 characters.",
                penalty=META_RULES["PENALTIES"]["long"],
                evidence={"current": length, "recommended": "120-160"}
            )

    # --------------------------------------------------
    # Rule: Pixel Width
    # --------------------------------------------------

    def _check_pixel_width(self, metrics):

        width = metrics["pixel_width"]

        if width > META_RULES["MAX_PIXEL_WIDTH"]:

            self.penalize(
                code="META_PIXEL_TOO_WIDE",
                issue="Meta description will be truncated in search results.",
                recommendation="Shorten the meta description to fit within ~920px.",
                penalty=META_RULES["PENALTIES"]["pixel"],
                evidence={
                    "pixel_width": width,
                    "max_pixel_width": META_RULES["MAX_PIXEL_WIDTH"]
                }
            )

    # --------------------------------------------------
    # Rule: Keyword Duplication
    # --------------------------------------------------

    def _check_duplicate_words(self, metrics):

        ratio = metrics["duplicate_ratio"]

        if ratio > META_RULES["MAX_DUPLICATE_RATIO"]:

            self.penalize(
                code="META_DUPLICATE_WORDS",
                issue="Meta description repeats the same words excessively.",
                recommendation="Vary word choice and avoid keyword stuffing.",
                penalty=META_RULES["PENALTIES"]["duplicates"],
                evidence={"duplicate_ratio": round(ratio, 2)}
            )

    # --------------------------------------------------
    # Rule: Generic Description
    # --------------------------------------------------

    def _is_generic(self, meta: str) -> bool:

        return meta.strip().lower() in META_RULES["GENERIC_DESCRIPTIONS"]

    def _check_generic(self, metrics):

        if not metrics["is_generic"]:
            return

        self.penalize(
            code="META_GENERIC",
            issue="Meta description is generic or a placeholder.",
            recommendation="Write a unique description summarizing the page content.",
            penalty=META_RULES["PENALTIES"]["generic"],
            evidence={"meta_description": metrics["meta_description"]}
        )

    # --------------------------------------------------
    # Rule: Call To Action
    # --------------------------------------------------

    def _has_cta(self, meta: str) -> bool:

        lowered = meta.lower()

        return any(cta in lowered for cta in META_RULES["CTA_WORDS"])

    def _check_cta(self, metrics):

        if metrics["has_cta"]:
            return

        self.penalize(
            code="META_NO_CTA",
            issue="Meta description lacks a call-to-action.",
            recommendation=(
                "Add an action-oriented phrase (e.g. 'Book now', "
                "'Learn more') to improve click-through rate."
            ),
            penalty=META_RULES["PENALTIES"]["no_cta"],
            evidence={"cta_present": False}
        )

    # --------------------------------------------------
    # Rule: Keyword Overlap With Title
    # --------------------------------------------------

    def _check_keyword_overlap(self, metrics):

        if metrics["keyword_overlap_with_title"]:
            return

        self.penalize(
            code="META_NO_KEYWORD_OVERLAP",
            issue="Meta description shares no keywords with the title.",
            recommendation=(
                "Reinforce the page's primary topic by echoing "
                "title keywords in the meta description."
            ),
            penalty=META_RULES["PENALTIES"]["no_keyword_overlap"],
            evidence={"overlap": []}
        )

    # --------------------------------------------------
    # Informational: Readability
    # --------------------------------------------------

    def _readability_score(self, meta: str):

        if not meta or textstat is None:
            return None

        try:
            return round(textstat.flesch_reading_ease(meta), 2)
        except Exception:
            return None
