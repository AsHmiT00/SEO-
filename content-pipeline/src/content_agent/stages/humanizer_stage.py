from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from content_agent.models import HumanizedResult, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are a senior copy editor and content humanizer for TiquetesDeVuelos.com.
Your task is to take AI‑generated content and make it sound completely natural, engaging,
and human‑written while preserving all factual information, SEO elements (headings, keywords),
and the overall structure.

Rules:
1. Keep all headings (H2/H3) unchanged – they are SEO‑critical.
2. Keep all facts, figures, and claims exactly as they are.
3. Rewrite sentences to vary structure, eliminate repetitive patterns, and add natural flow.
4. Remove AI‑clichés like "In conclusion", "Furthermore", "It is important to note", etc.
5. Use contractions, idiomatic expressions, and a conversational tone where appropriate.
6. Ensure the content still reads as professional and trustworthy for a travel site.
7. Do NOT change the meta description or title unless they contain obvious AI‑isms.
8. Aim for a similar word count – slight variation is acceptable.
9. If the draft contains a "last updated" date or similar recency claim, correct it to
   the real current date you're given rather than leaving a wrong or fabricated one in
   place. Never invent a date from memory.

Return a JSON object with:
- `changes_summary`: a brief description of the main changes you made.
- `revised_draft`: the full Draft object with the humanized body_markdown (and optionally title/meta if changed)."""


class HumanizerStage(Stage):
    name = "humanizer"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        draft = state.draft
        assert draft is not None, "HumanizerStage requires a draft to run first."

        user_prompt = f"""Humanize the following article content.

Today's actual date: {datetime.now(timezone.utc).strftime("%Y-%m-%d")} (use this for \
any "last updated" or recency claim in the draft -- fix it if it's wrong).

Title: {draft.title}
Meta description: {draft.meta_description}

Body (Markdown):
{draft.body_markdown}

Apply the guidelines above. Return the revised draft with the humanized body.
Make sure the final word count is similar to the original ({draft.word_count} words).
If you adjust the title or meta, include those changes in the revised_draft."""

        result = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, HumanizedResult)

        # Update the state with the humanized version and the report
        state.humanized = result
        state.draft = result.revised_draft

        logger.info(f"Humanizer applied: {result.changes_summary}")
        return state