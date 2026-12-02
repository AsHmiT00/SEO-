from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from urllib.parse import urljoin

import httpx
from loguru import logger

from content_agent.models import InternalLinkingSchemaResult, RunState
from content_agent.site_discovery import WebsiteDiscovery
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are the internal-linking and structured-data specialist for \
TiquetesDeVuelos.com. You do two things for a finalized article:

1. Internal linking: suggest 2-5 internal links to OTHER PAGES FROM THE REAL, CURRENT \
   URL LIST PROVIDED TO YOU, and insert them as markdown links directly into \
   `revised_draft`'s body, using natural anchor text. You are given the site's actual, \
   just-fetched sitemap URLs -- you MUST only pick `suggested_slug` values from that \
   list, never invent, guess, or reconstruct a plausible-looking URL. If fewer than 2 \
   real URLs on the list are genuinely relevant to this article, suggest fewer links \
   (even zero) rather than inventing one to hit a quota. Be conservative: only suggest \
   links that are genuinely useful to a reader.

2. Schema markup: produce valid JSON-LD for this page combining, as applicable, \
   `Article` (headline, description), `BreadcrumbList` (home > page-type category > this \
   page, using the slug), and `FAQPage` (if the article has FAQ-style Q&A content) into a \
   single `@graph` JSON-LD script. The JSON must be syntactically valid JSON -- no trailing \
   commas, no comments."""


def _url_is_live(url: str, timeout: float = 8.0) -> bool:
    """Confirm a URL actually resolves right now, not just that it's listed
    in the sitemap -- a sitemap can be stale even when discovery itself
    succeeds (a page can be removed/renamed without the sitemap updating)."""
    try:
        response = httpx.head(url, timeout=timeout, follow_redirects=True)
        if response.status_code == 405:
            # Some servers don't support HEAD -- fall back to a lightweight GET.
            response = httpx.get(url, timeout=timeout, follow_redirects=True)
        return response.status_code < 400
    except Exception as e:
        logger.warning(f"Live-link check failed for {url}: {e}")
        return False


def _fix_schema_dates(json_ld: str, published_date: str, modified_date: str) -> str:
    """Don't trust the LLM's datePublished/dateModified -- it has been
    observed inventing plausible-but-fake dates. Overwrite with real,
    known-accurate values: the run's actual creation date and today's
    real date."""
    try:
        data = json.loads(json_ld)
    except Exception:
        return json_ld  # already validated as parseable JSON earlier; defensive fallback

    graph = data.get("@graph", [])
    for node in graph:
        if isinstance(node, dict) and node.get("@type") == "Article":
            node["datePublished"] = published_date
            node["dateModified"] = modified_date
    return json.dumps(data, ensure_ascii=False)


_MD_LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)]*)\)')
_HREF_RE = re.compile(r'href="([^"]*)"')
_ACTION_RE = re.compile(r'action="([^"]*)"')
# A real destination looks like an absolute URL or a site-relative path.
# Anything else -- "#", empty parens, or a placeholder token some stage
# left behind (a CTA marker, "TODO", a literal word describing the intent
# rather than a link, etc.) is never worth an HTTP call and is always
# invalid. Deliberately generic (shape-based, not a token denylist) so it
# catches whatever placeholder convention any given stage happens to use,
# not just ones we've seen before.
_URL_SHAPE_RE = re.compile(r'^(https?://|/)\S+$')
# Catches a markdown link opener that was never completed with a
# destination at all -- e.g. "[**Book now**] *" with no "(url)" following.
# This has been observed as a CTA left genuinely unclickable rather than
# pointing at a broken URL. Applied AFTER the three regexes above, so any
# already-intact "[text](url)" pair is untouched (lookahead excludes "("
# and "[" immediately following the closing bracket).
_DANGLING_BRACKET_RE = re.compile(r'\[([^\]]+)\](?!\(|\[)')


def _verify_and_fix_body_links(body_markdown: str, base_url: str) -> tuple[str, list[str]]:
    """The suggestion-verification above only covers links THIS stage itself
    proposes. Writer/Humanizer/Optimization can bake markdown links or raw
    HTML (<a href>, <form action>) directly into the body earlier in the
    pipeline, and those never get checked against the real site at all.
    This does one final live-resolution sweep over the ENTIRE final body --
    markdown links, hrefs, and form actions alike -- and neutralizes
    anything that doesn't actually resolve, rather than publishing a
    broken/unverified link. Returns (fixed_body, list_of_neutralized_urls)."""
    dropped: list[str] = []

    def _resolve(url: str) -> str:
        if url.startswith(("http://", "https://")):
            return url
        return urljoin(base_url.rstrip("/") + "/", url.lstrip("/"))

    def _is_valid(url: str) -> bool:
        # Reject anything that isn't actually shaped like a URL first --
        # "#", empty parens, or any other non-URL placeholder a stage left
        # behind is never a real destination, so there's no point spending
        # an HTTP call on it. Only URL-shaped strings go on to the live
        # HEAD/GET check.
        if not _URL_SHAPE_RE.match(url):
            return False
        return _url_is_live(_resolve(url))

    def _fix_md_link(match: "re.Match") -> str:
        text, url = match.group(1), match.group(2)
        if _is_valid(url):
            return match.group(0)
        dropped.append(url)
        return text  # drop the broken link, keep the anchor text readable

    def _fix_href(match: "re.Match") -> str:
        url = match.group(1)
        if _is_valid(url):
            return match.group(0)
        dropped.append(url)
        return f'href="{base_url}"'

    def _fix_action(match: "re.Match") -> str:
        url = match.group(1)
        if _is_valid(url):
            return match.group(0)
        dropped.append(url)
        return f'action="{base_url}"'

    def _fix_dangling_bracket(match: "re.Match") -> str:
        text = match.group(1)
        dropped.append(f"[{text}] (no destination given)")
        return f"[{text}]({base_url})"

    fixed = _MD_LINK_RE.sub(_fix_md_link, body_markdown)
    fixed = _HREF_RE.sub(_fix_href, fixed)
    fixed = _ACTION_RE.sub(_fix_action, fixed)
    fixed = _DANGLING_BRACKET_RE.sub(_fix_dangling_bracket, fixed)
    return fixed, dropped


class InternalLinkingSchemaStage(Stage):
    name = "internal_linking_schema"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        draft = state.draft
        outline = state.outline
        brief = state.brief
        assert draft is not None, "InternalLinkingSchemaStage requires a finalized draft to run first"

        faq_context = (
            f"FAQs for this page: {'; '.join(outline.faqs)}"
            if outline is not None and outline.faqs
            else "No FAQ list from the outline; only add FAQPage schema if the draft body "
            "itself contains clear Q&A content."
        )

        # Fetch the site's REAL, current URLs right now -- never rely on
        # the LLM to guess or remember a slug, since site URLs change and
        # the model has no way to know that on its own.
        real_urls: list[str] = []
        discovery_failed = False
        try:
            real_urls = WebsiteDiscovery(deps.settings.site_base_url).discover()
        except Exception as e:
            logger.warning(f"Site discovery failed, skipping internal linking: {e}")
            discovery_failed = True

        if not real_urls:
            url_context = (
                "No real site URLs could be fetched right now (sitemap unreachable or "
                "empty). Do NOT invent or guess any internal links -- return an empty "
                "`internal_linking.suggestions` list and leave the body without new "
                "internal links this run."
            )
        else:
            url_list = "\n".join(f"- {u}" for u in real_urls[:300])
            url_context = f"""Real, current site URLs (fetched just now -- only choose \
`suggested_slug` values from this exact list, verbatim):
{url_list}"""

        user_prompt = f"""Add internal links and generate schema markup for this article.

Page type: {brief.page_type}
Slug: {outline.slug if outline is not None else "unknown"}
Target country: {brief.target_country}
Language: {brief.language}
{faq_context}

{url_context}

Title: {draft.title}
Meta description: {draft.meta_description}

Body (Markdown):
{draft.body_markdown}

Return `internal_linking.suggestions` (each with anchor_text, placement, target_topic, and \
suggested_slug -- suggested_slug MUST be one of the real URLs given above, verbatim, or \
omitted if none fit), the full `revised_draft` with those links inserted as markdown into \
the body, and `schema_markup` with `schema_types` and a single valid JSON-LD `json_ld` string \
covering Article + BreadcrumbList (+ FAQPage if applicable)."""

        result = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, InternalLinkingSchemaResult)

        # Guard against the model returning near-valid-but-broken JSON: fail loudly here
        # rather than silently checkpointing schema markup that would break the page.
        json.loads(result.schema_markup.json_ld)

        # Deterministic fix: overwrite datePublished/dateModified with real
        # values (the run's actual creation date, and today's real date)
        # instead of trusting whatever plausible-looking date the LLM picked.
        published_date = state.created_at.date().isoformat()
        modified_date = datetime.now(timezone.utc).date().isoformat()
        result.schema_markup.json_ld = _fix_schema_dates(
            result.schema_markup.json_ld, published_date, modified_date
        )

        # Guard 1: drop any suggestion that isn't verbatim in the real URL list we
        # fetched (model ignoring the real-URL constraint).
        # Guard 2: for whatever survives that, confirm it's actually LIVE right now
        # with a real HTTP check -- a sitemap entry can be stale even when the
        # sitemap itself was fetched successfully (page removed/renamed since).
        if real_urls:
            real_url_set = set(real_urls)
            in_sitemap = [
                s for s in result.internal_linking.suggestions
                if s.suggested_slug in real_url_set
            ]
            dropped_not_in_sitemap = len(result.internal_linking.suggestions) - len(in_sitemap)
            if dropped_not_in_sitemap:
                logger.warning(
                    f"Dropped {dropped_not_in_sitemap} internal-link suggestion(s) not "
                    "present in the real, current sitemap (model ignored the constraint)."
                )

            verified_suggestions = []
            for s in in_sitemap:
                if _url_is_live(s.suggested_slug):
                    verified_suggestions.append(s)
                else:
                    logger.warning(
                        f"Dropped internal link to {s.suggested_slug!r}: listed in "
                        "sitemap but did not resolve live (404/error) -- stale sitemap entry."
                    )
            dropped_dead = len(in_sitemap) - len(verified_suggestions)

            result.internal_linking.suggestions = verified_suggestions
            result.internal_linking.degraded_mode = False
            if dropped_not_in_sitemap or dropped_dead:
                result.internal_linking.notes = (
                    (result.internal_linking.notes or "")
                    + f" {dropped_not_in_sitemap} suggestion(s) dropped (not in sitemap), "
                    f"{dropped_dead} dropped (in sitemap but not live/resolving)."
                ).strip()
        else:
            result.internal_linking.suggestions = []
            result.internal_linking.degraded_mode = True
            result.internal_linking.notes = (
                (result.internal_linking.notes or "")
                + " No real site URLs were available this run (discovery failed or "
                "returned nothing); internal linking was skipped rather than guessed."
            ).strip()

        # Final sweep: check EVERY link/href/form-action in the actual final
        # body -- not just this stage's own suggestions -- since Writer/
        # Humanizer/Optimization can bake raw markdown links or HTML directly
        # into the body without ever going through the suggestion mechanism.
        fixed_body, neutralized = _verify_and_fix_body_links(
            result.revised_draft.body_markdown, deps.settings.site_base_url
        )
        result.revised_draft.body_markdown = fixed_body
        if neutralized:
            logger.warning(
                f"Neutralized {len(neutralized)} broken/unverified link(s) found "
                f"baked directly into the body (not via suggestions): {neutralized}"
            )
            result.internal_linking.notes = (
                (result.internal_linking.notes or "")
                + f" {len(neutralized)} additional raw link(s)/form action(s) found "
                f"directly in the body were unverified or broken and neutralized: "
                f"{', '.join(neutralized)}."
            ).strip()

        state.internal_linking = result.internal_linking
        state.schema_markup = result.schema_markup
        state.draft = result.revised_draft
        return state