from __future__ import annotations

import re
from datetime import datetime, timezone

from loguru import logger

from content_agent.models import QAReport, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are the final QA reviewer for TiquetesDeVuelos.com. You ensure
content is publish-ready: factually accurate, properly formatted, SEO-optimized, and
free of errors. This is the LAST review before publishing. Be thorough but pragmatic.

You are also the last line of defense against fabricated content that earlier stages
may have introduced: invented author bylines/credentials, invented company statistics
("100,000 customers", "10 million searches", etc.), invented tools or features, invented
contact details, or a wrong/guessed "last updated" date. Treat any of these as a real
issue to fix (generalize or remove), not a stylistic choice to leave alone.

LANGUAGE CONSISTENCY IS MANDATORY, NOT OPTIONAL: if any part of the title, meta
description, or body is not fully written in the article's required language, you MUST
rewrite/translate that content into the required language as part of `revised_draft` --
this is a required fix you perform yourself, not a note you leave for someone else to
handle later. "Beyond scope" is never an acceptable reason to leave a language mismatch
unfixed; a mixed-language article is not publish-ready. If you cannot fully rewrite the
whole body for length reasons, translate it in full anyway -- do not partially translate
and describe the rest as needing future work. Set `passed` to false if, for any reason,
the returned `revised_draft` still contains content not in the required language."""

# Matches any 4-digit year (20xx) appearing on a line that mentions an
# "actualiz*" (update/freshness) term, e.g. "actualización", "actualizado".
# Used as a deterministic code-level fix because the LLM has been observed
# silently changing a correctly-given current year to an earlier one even
# when explicitly told the real date -- prompting alone isn't reliable
# enough for this specific failure mode, so we don't trust the model's
# output year and overwrite it here instead.
_UPDATE_LINE_YEAR_RE = re.compile(r"(20\d{2})")
_UPDATE_KEYWORD_RE = re.compile(r"actualiz", re.IGNORECASE)


def _fix_stale_update_years(text: str) -> str:
    if not text:
        return text
    current_year = str(datetime.now(timezone.utc).year)
    lines = text.split("\n")
    fixed_lines = []
    changed = False
    for line in lines:
        if _UPDATE_KEYWORD_RE.search(line) and _UPDATE_LINE_YEAR_RE.search(line):
            new_line, n = _UPDATE_LINE_YEAR_RE.subn(current_year, line)
            if new_line != line:
                changed = True
            fixed_lines.append(new_line)
        else:
            fixed_lines.append(line)
    if changed:
        logger.info(
            "QA post-fix: corrected a stale year on a freshness/update line "
            f"to the real current year ({current_year})."
        )
    return "\n".join(fixed_lines)


class QAStage(Stage):
    name = "qa"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        draft = state.draft
        brief = state.brief
        research = state.research
        assert draft is not None, "QAStage requires a draft to run first"
        assert research is not None, "QAStage requires research to run first"

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        user_prompt = f"""Perform final QA on this draft article.

Today's real date is {today}. Any "last updated" or freshness date in the draft must
match this real date -- fix it if it shows a different (guessed/stale) date.

Required language for this entire article: {brief.language}. This is not a suggestion --
if any sentence, section, or phrase in the draft below is not in {brief.language}, you
must translate it as part of your `revised_draft`. Do not leave any part unfixed or note
it as future work.

Title: {draft.title}
Meta description: {draft.meta_description}
Page type: {brief.page_type}
Target keyword: {research.primary_keyword}
Secondary keywords: {', '.join(research.secondary_keywords) if research.secondary_keywords else 'none'}

Body (Markdown):
{draft.body_markdown}

Check for:
1. Factual accuracy – compare against the research brief; flag any unsupported claims.
2. Fabricated content – any invented author bio/credentials, invented company statistics,
   invented tools/features, or invented contact details not supported by the research
   brief must be flagged and fixed (generalized or removed).
3. Freshness – any "last updated" or date reference must match today's real date above.
4. Language consistency – EVERY part of the draft (title, meta, headings, body, FAQs)
   must be entirely in {brief.language}. Translate anything that isn't, in full, as part
   of `revised_draft`. This is a required fix, not an optional note.
5. Spelling and grammar – fix any errors.
6. SEO best practices – keyword presence in title, meta, H1 (if any), H2s; meta description length (120‑160 chars).
7. Link validity – ensure internal links (from earlier stage) have sensible anchor text; if any suggested links seem broken or irrelevant, adjust.
8. Formatting – proper Markdown, no stray characters, image alt text present.
9. CTA effectiveness – is the call‑to‑action clear and aligned with the business goal?
10. Overall readability – flow, paragraph length, use of lists.

Return a QA report with:
- `issues_found`: a list of dicts with "issue" and "fix_applied".
- `passed`: true only if all checks pass after your fixes, including full language consistency.
- `revised_draft`: the full draft with all fixes applied -- entirely in {brief.language}.
- `notes`: any additional commentary.

Return a single JSON object matching the QAReport schema."""

        result = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, QAReport)

        # Deterministic safety net: don't just trust the LLM's year even
        # though we told it today's real date -- correct any mismatched
        # year on an update/freshness line in code, guaranteed accurate.
        result.revised_draft.title = _fix_stale_update_years(result.revised_draft.title)
        result.revised_draft.meta_description = _fix_stale_update_years(
            result.revised_draft.meta_description
        )
        result.revised_draft.body_markdown = _fix_stale_update_years(
            result.revised_draft.body_markdown
        )

        state.qa = result
        state.draft = result.revised_draft
        logger.info(f"QA stage completed. Passed: {result.passed}, issues fixed: {len(result.issues_found)}")
        return state