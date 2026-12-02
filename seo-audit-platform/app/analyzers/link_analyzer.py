"""
Module: link_analyzer.py

Purpose:
Production-grade internal/external Link analyzer.

Pipeline:
analyze()
    -> collect_metrics()
    -> store_metrics()
    -> run_validations()
    -> build_result()
"""

from collections import Counter
from urllib.parse import urlparse

from app.analyzers.base_analyzer import BaseAnalyzer
from app.analyzers.core.constants import LINK_RULES

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult


class LinkAnalyzer(BaseAnalyzer):

    analyzer_name = "Link Analyzer"

    # --------------------------------------------------
    # Entry Point
    # --------------------------------------------------

    def analyze(
        self,
        page: ParsedPage
    ) -> AnalyzerResult:

        self.reset()

        links = page.all_links or []

        metrics = self._collect_metrics(links)

        self._store_metrics(metrics)

        self._run_validations(metrics)

        return self.build_result()

    # --------------------------------------------------
    # Metrics Collection
    # --------------------------------------------------

    def _collect_metrics(self, links: list) -> dict:

        metrics = {"total_links": len(links)}

        if not links:
            return metrics

        internal = 0
        external = 0
        nofollow = 0
        empty_anchor = 0
        generic_anchor = 0
        non_https = 0

        urls = []
        anchors = []
        domains = Counter()

        for link in links:

            url = link.get("url", "")
            anchor = link.get("anchor", "").strip()

            urls.append(url)
            anchors.append(anchor.lower())

            if link.get("internal"):
                internal += 1
            else:
                external += 1

            if link.get("nofollow"):
                nofollow += 1

            if anchor == "":
                empty_anchor += 1
            elif anchor.lower() in LINK_RULES["GENERIC_ANCHORS"]:
                generic_anchor += 1

            if url.startswith("http://"):
                non_https += 1

            domains[urlparse(url).netloc] += 1

        duplicate_links = sum(
            count - 1
            for count in Counter(urls).values()
            if count > 1
        )

        duplicate_anchor = sum(
            count - 1
            for count in Counter(anchors).values()
            if count > 1 and anchors
        )

        unique_anchor_ratio = (
            round(len(set(anchors)) / len(anchors), 2)
            if anchors else 0
        )

        metrics.update({

            "internal_links": internal,
            "external_links": external,
            "nofollow_links": nofollow,

            "empty_anchor": empty_anchor,
            "generic_anchor": generic_anchor,

            "non_https_links": non_https,

            "duplicate_links": duplicate_links,
            "duplicate_anchor": duplicate_anchor,

            "unique_anchor_ratio": unique_anchor_ratio,

            "https_ratio": round(
                (len(links) - non_https) / len(links), 2
            ),

            "top_domains": dict(domains.most_common(10))

        })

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

        if metrics["total_links"] == 0:

            self.penalize(
                code="LINK_NONE",
                issue="No links found.",
                recommendation="Add internal navigation links.",
                penalty=LINK_RULES["PENALTIES"]["no_links"],
                evidence={}
            )

            return

        self._check_internal_links(metrics)

        self._check_orphan_risk(metrics)

        self._check_external_links(metrics)

        self._check_empty_anchors(metrics)

        self._check_generic_anchors(metrics)

        self._check_https(metrics)

        self._check_duplicate_links(metrics)

        self._check_anchor_diversity(metrics)

    # --------------------------------------------------
    # Rules
    # --------------------------------------------------

    def _check_internal_links(self, metrics):

        if metrics["internal_links"] >= LINK_RULES["MIN_INTERNAL_LINKS"]:
            return

        self.penalize(
            code="LINK_FEW_INTERNAL",
            issue="Too few internal links.",
            recommendation="Increase internal linking to improve crawlability and link equity.",
            penalty=LINK_RULES["PENALTIES"]["few_internal"],
            evidence={"internal_links": metrics["internal_links"]}
        )

    def _check_orphan_risk(self, metrics):

        if metrics["internal_links"] > 0:
            return

        self.penalize(
            code="LINK_ORPHAN_RISK",
            issue="Page has zero internal outbound links.",
            recommendation=(
                "Link to other relevant pages on the site so crawlers and "
                "users can discover related content and link equity flows properly."
            ),
            penalty=LINK_RULES["PENALTIES"]["orphan_risk"],
            evidence={"internal_links": 0}
        )

    def _check_external_links(self, metrics):

        if metrics["external_links"] > 0:
            return

        self.penalize(
            code="LINK_NO_EXTERNAL",
            issue="No external links.",
            recommendation="Reference trusted external sources where appropriate.",
            penalty=LINK_RULES["PENALTIES"]["no_external"],
            evidence={}
        )

    def _check_empty_anchors(self, metrics):

        count = metrics["empty_anchor"]

        if count == 0:
            return

        penalties = LINK_RULES["PENALTIES"]

        self.penalize(
            code="LINK_EMPTY_ANCHOR",
            issue=f"{count} empty anchor text(s) found.",
            recommendation="Use descriptive anchor text for every link.",
            penalty=min(penalties["empty_anchor_cap"], count * penalties["empty_anchor"]),
            evidence={"empty_anchor": count}
        )

    def _check_generic_anchors(self, metrics):

        count = metrics["generic_anchor"]

        if count == 0:
            return

        penalties = LINK_RULES["PENALTIES"]

        self.penalize(
            code="LINK_GENERIC_ANCHOR",
            issue="Generic anchor text detected (e.g. 'click here').",
            recommendation="Replace generic anchor text with descriptive keywords.",
            penalty=min(penalties["generic_anchor_cap"], count * penalties["generic_anchor"]),
            evidence={"generic_anchor": count}
        )

    def _check_https(self, metrics):

        count = metrics["non_https_links"]

        if count == 0:
            return

        penalties = LINK_RULES["PENALTIES"]

        self.penalize(
            code="LINK_NON_HTTPS",
            issue="HTTP (non-secure) links detected.",
            recommendation="Use HTTPS links whenever possible.",
            penalty=min(penalties["non_https_cap"], count * penalties["non_https"]),
            evidence={"non_https_links": count}
        )

    def _check_duplicate_links(self, metrics):

        if metrics["duplicate_links"] > 0:

            self.penalize(
                code="LINK_DUPLICATE_URL",
                issue="Duplicate links detected.",
                recommendation="Avoid linking repeatedly to the same URL.",
                penalty=LINK_RULES["PENALTIES"]["duplicate_links"],
                evidence={"duplicate_links": metrics["duplicate_links"]}
            )

        if metrics["duplicate_anchor"] > 5:

            self.penalize(
                code="LINK_DUPLICATE_ANCHOR",
                issue="Repeated anchor text detected across many links.",
                recommendation="Diversify anchor text.",
                penalty=LINK_RULES["PENALTIES"]["duplicate_anchor"],
                evidence={"duplicate_anchor": metrics["duplicate_anchor"]}
            )

    def _check_anchor_diversity(self, metrics):

        ratio = metrics["unique_anchor_ratio"]

        if ratio == 0:
            return

        if ratio >= (1 - LINK_RULES["MAX_DUPLICATE_ANCHOR_RATIO"]):
            return

        self.penalize(
            code="LINK_LOW_ANCHOR_DIVERSITY",
            issue="Low anchor text diversity across links.",
            recommendation="Use a wider variety of descriptive anchor text.",
            penalty=LINK_RULES["PENALTIES"]["low_anchor_diversity"],
            evidence={"unique_anchor_ratio": ratio}
        )
