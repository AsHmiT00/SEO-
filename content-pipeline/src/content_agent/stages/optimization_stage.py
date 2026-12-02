from __future__ import annotations

from content_agent.models import OptimizationResult, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are the optimization reviewer for TiquetesDeVuelos.com. You run \
three checklists against a fact-checked draft and fix whatever fails, in one pass:

SEO (traditional search): primary/secondary keyword present naturally in title, \
meta description, and early body content; meta description is 120-160 characters and \
reads as compelling copy, not a keyword-stuffed fragment; heading hierarchy is logical \
(no skipped levels, no duplicate H2s); the piece reads as genuinely useful, not thin.

GEO (generative-engine optimization, i.e. how AI answer engines like ChatGPT/Gemini/AI \
Overviews summarize this page): each major section leads with a clear, directly quotable \
answer or definition in its first 1-2 sentences, before elaboration; facts are presented \
in a structured, extractable way (short paragraphs, lists where natural) rather than \
buried in long narrative prose.

AEO (answer-engine / featured-snippet / voice-search optimization): FAQ entries are \
phrased as real questions with concise, self-contained direct answers immediately \
following (answerable in one voice-assistant-length sentence before any elaboration); \
at least one section is structured so it could stand alone as a featured snippet.

You do not alter facts or hedges the fact-checker already applied -- you only restructure, \
tighten, or add framing sentences for these three checklists. If the draft already passes a \
check, do not needlessly rewrite that part."""


class OptimizationStage(Stage):
    name = "optimization"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        draft = state.draft
        research = state.research
        assert draft is not None, "OptimizationStage requires a fact-checked draft to run first"

        keyword_context = (
            f"Primary keyword: {research.primary_keyword}\n"
            f"Secondary keywords: {', '.join(research.secondary_keywords) or 'none'}\n"
            f"Search intent: {research.search_intent}"
            if research is not None
            else "No research keyword data available for this run."
        )

        user_prompt = f"""Run the SEO, GEO, and AEO checklists against this draft and \
apply fixes directly, in one revised version.

{keyword_context}

Title: {draft.title}
Meta description: {draft.meta_description}

Body (Markdown):
{draft.body_markdown}

Return every checklist item you evaluated (whether it passed as-is, and what fix you \
applied if not) across `report.seo_checks`, `report.geo_checks`, and `report.aeo_checks`, \
a short `report.summary` of the overall changes, and the full `revised_draft` with fixes \
applied and `word_count` recomputed."""

        result = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, OptimizationResult)

        state.optimization = result.report
        state.draft = result.revised_draft
        return state
