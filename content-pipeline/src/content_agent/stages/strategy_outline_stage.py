from __future__ import annotations

from content_agent.flight_data.prompt_context import format_flight_facts_for_prompt
from content_agent.models import ContentOutline, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are a senior content strategist for TiquetesDeVuelos.com. \
Given research about a keyword and audience, plus a live analysis of what's \
actually ranking right now, you design a content outline that is genuinely \
more useful than the competing pages -- not generically "better," but \
structured to cover the specific gaps and weaknesses those real competitor \
pages have. You write for both human readers and AI answer engines (clear \
direct answers, logical heading hierarchy, scannable structure). You write in \
the page's target language."""

_STRUCTURED_OUTLINE_SPEC = """
STRUCTURED DATA FORMAT -- MANDATORY OUTLINE STRUCTURE

This outline is for a data-dense route landing page, not a narrative \
article. The outline MUST use exactly these H2 sections, in this order, \
and MUST NOT add narrative-style H2s outside this list. Each section's \
key_points should note which fields/table columns that section needs \
(e.g. for AIRLINES: "table columns: Airline | Flight Type | Duration") so \
the writer stage has enough structure without re-deriving it:

1. Header/Intro -- Origin (Code - Airport) to Destination (Code - Airport), \
   1-2 sentence summary, reference price placeholder, search CTA.
2. THE ROUTE IN FIGURES -- bulleted stats: Distance, Average Duration, \
   Direct Flights, Airlines (count).
3. AIRLINES -- must become a Markdown table with EXACTLY these columns, \
   no more and no fewer: Airline | Flight Type | Duration.
4. WHEN TO FLY -- short factual paragraph (seasons/weather) + optional \
   Monthly Calendar table with exactly these columns if included: \
   Month | Demand | Tariff Trend | Weather | Note.
5. AIRPORTS -- origin/destination details + optional Alternatives table \
   with exactly these columns if included: \
   Airport | Distance to Center | When it's convenient.
6. TRAVEL REQUIREMENTS -- bulleted blocks: Passport, Visa, Currency, \
   Immigration form.
7. TIPS -- bulleted list of quick, concrete advice.
8. BOOKING -- numbered list: 1. Compare fares 2. Speak to advisor \
   3. Confirm rate 4. 24/7 support.
9. FREQUENTLY ASKED QUESTIONS -- short Q&A pairs (use the outline's faqs \
   field for these as usual).
10. TRUST -- short bullet blocks: IATA, 24/7 Support, 100% Transparency.

Column discipline (applies to every table above, whichever fields/columns \
end up in the outline's key_points for that section): once a section's \
column set is fixed in this outline, the writer stage must not add, \
remove, merge, or rename columns for that table. Any additional fact \
about a row that doesn't fit the fixed columns (loyalty programs, baggage \
notes, service details, etc.) belongs in that section's short intro \
sentence(s) or in TIPS -- not as an extra column turning a table cell into \
a narrative paragraph.

Do not invent additional top-level sections. Do not merge or reorder these. \
Competitor-analysis findings should inform WHAT specific stats/facts go \
into each section's key_points, not the section structure itself -- the \
structure is fixed by this spec regardless of what competitors do."""


class StrategyOutlineStage(Stage):
    name = "strategy_outline"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        brief = state.brief
        research = state.research
        competitor_analysis = state.competitor_analysis
        assert research is not None, "StrategyOutlineStage requires research to run first"

        degraded_note = (
            "\nNote: underlying research was produced without live SERP data -- "
            "keep claims general rather than citing specific fabricated competitor details.\n"
            if research.degraded_mode
            else ""
        )

        if competitor_analysis is not None and not competitor_analysis.degraded_mode:
            competitor_context = f"""
Live competitor analysis (from actually-scraped top-ranking pages -- use this \
directly to decide what to cover better, not just the research summary above):
- Common patterns across competitors: {", ".join(competitor_analysis.common_patterns) or "none"}
- Content gaps found (cover these explicitly to differentiate): {", ".join(competitor_analysis.content_gaps) or "none"}
- Structural patterns observed (heading style, FAQ usage, lists, etc.): {", ".join(competitor_analysis.structural_patterns) or "none"}
- Key entities competitors mention: {", ".join(competitor_analysis.key_entities) or "none"}
- Recommended differentiation strategy: {competitor_analysis.differentiation_strategy}

Build the outline so it structurally and substantively beats these specific \
pages -- match their useful structural patterns where sensible, but prioritize \
the content gaps above over anything else."""
        else:
            competitor_context = (
                "\nNo live competitor page data available for this run -- base "
                "differentiation on general best practices for this keyword type, "
                "not fabricated specifics about competitors.\n"
            )

        user_prompt = f"""Content brief:
- Topic: {brief.topic}
- Page type: {brief.page_type}
- Target country: {brief.target_country}
- Language: {brief.language}
- Business goal: {brief.business_goal or "not specified"}

Research:
- Primary keyword: {research.primary_keyword}
- Secondary keywords: {", ".join(research.secondary_keywords) or "none"}
- Search intent: {research.search_intent}
- Entities to cover: {", ".join(research.entities) or "none"}
- Competitor summary: {research.competitor_summary}
- Content gaps to exploit: {", ".join(research.content_gaps) or "none"}
{degraded_note}
{competitor_context}
{format_flight_facts_for_prompt(state.flight_route_facts)}
Produce a content outline: 3 title options plus your chosen title, a meta \
description (120-160 characters -- this is a hard requirement, not a \
suggestion; write a complete, compelling sentence that uses the space, not \
a short phrase), a URL slug, an ordered list of H2/H3 sections each with \
key points to cover, a set of FAQ questions worth answering, and a short \
note on the call-to-action approach given the business goal. Write all \
text in {brief.language}."""

        system_prompt = _SYSTEM_PROMPT
        if brief.content_format == "structured":
            system_prompt += "\n\n" + _STRUCTURED_OUTLINE_SPEC

        outline = deps.llm.generate_structured(system_prompt, user_prompt, ContentOutline)
        state.outline = outline
        return state