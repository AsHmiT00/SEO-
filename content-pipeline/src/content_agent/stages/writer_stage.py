from __future__ import annotations

from datetime import datetime, timezone

from content_agent.entry_requirements import get_entry_requirement_note
from content_agent.flight_data.prompt_context import format_flight_facts_for_prompt
from content_agent.models import Draft, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are a senior travel content writer for \
TiquetesDeVuelos.com. You write natural, helpful, accurate prose for flight \
and travel pages, following an approved outline exactly (do not skip or \
reorder sections). You never invent specific prices, schedules, or policies \
you weren't given -- use general, verifiably-safe language for anything you're \
not certain of (e.g. "prices vary by season" rather than a specific fare). \
You write entirely in the requested language.

You are given the underlying research brief (live search context, entities, \
content gaps) alongside the outline. Use it actively:
- Where research surfaced a specific, sourced detail (a named entity, a \
  current event, a specific policy change, a competitor gap), work it into \
  the relevant section instead of writing generically -- this is what makes \
  the page more useful and current than competitors, not padding.
- Where research says a detail is uncertain or was produced in degraded mode \
  (no live data), fall back to the safe general phrasing as usual -- do not \
  invent specifics to fill the gap.
- Prioritize covering the `content_gaps` from research explicitly; these are \
  the reasons this page should outperform what's currently ranking."""

_STRUCTURED_WRITER_SPEC = """
STRUCTURED DATA FORMAT -- MANDATORY WRITING RULES

This article is a data-dense route/landing page, not a narrative article. \
Follow the outline's H2 sections exactly as given -- do not add narrative \
transitions between them or merge sections into flowing prose.

Formatting rules:
- Do NOT write long narrative paragraphs. Each section gets at most 1-2 \
  short introductory sentences before moving into lists/tables.
- Present ALL comparative or tabular data (airlines, monthly calendar, \
  airport alternatives) as proper Markdown tables with a header row and a \
  separator row (e.g. `| Airline | Flight Type | Duration |` then \
  `|---|---|---|`) -- never as prose describing the same data.
- Use bulleted lists for discrete facts (route figures, travel \
  requirements, tips, trust signals) rather than sentences joining them \
  with "and"/"additionally".
- Use a numbered list for the BOOKING section steps.
- Keep FAQ answers short and direct -- 1-3 sentences each, no padding.

Fixed table columns -- do not extend them:
- Each table's column set is fixed by the outline's key_points for that \
  section (e.g. an AIRLINES table with columns "Airline | Flight Type | \
  Duration" stays exactly those 3 columns for every row). Do not add extra \
  columns to fit in more information about a row -- an extra column that's \
  really a paragraph of prose per row (loyalty programs, baggage policy \
  detail, service notes, etc.) defeats the point of a scannable table and \
  is a formatting violation, not a bonus.
- If there's a genuinely useful fact about a specific row that doesn't fit \
  the fixed columns, put it in that section's short intro sentence(s), or \
  in TIPS if it's general advice -- never as a new column or a run-on cell.

Pricing/fact-safety rule:
- If research/competitor data does not contain a specific verified current \
  price, use the literal placeholder "$XXX USD" (round trip) rather than \
  inventing or estimating a number. Do not present a placeholder price as \
  if it were verified.
- All other fact-accuracy instructions above still apply in full -- \
  structured format changes presentation only, not factual standards.

The output must remain valid Markdown (proper table syntax, proper list \
syntax) since it is parsed downstream by fact-check, QA, and exported to \
.docx."""


class WriterStage(Stage):
    name = "writer"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        brief = state.brief
        outline = state.outline
        research = state.research
        assert outline is not None, "WriterStage requires an approved outline to run first"

        sections_text = "\n".join(
            f"{'###' if s.level == 3 else '##'} {s.heading}\n"
            + "\n".join(f"  - {p}" for p in s.key_points)
            for s in outline.sections
        )
        faqs_text = "\n".join(f"- {q}" for q in outline.faqs) or "none"
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        if research is not None:
            research_context = f"""Research brief for this article (use actively, per system prompt):
- Primary keyword: {research.primary_keyword}
- Secondary keywords: {", ".join(research.secondary_keywords) or "none"}
- Search intent: {research.search_intent}
- Entities to reference where relevant: {", ".join(research.entities) or "none"}
- Competitor summary: {research.competitor_summary}
- Content gaps to fill (cover these explicitly, they're the differentiation): {", ".join(research.content_gaps) or "none"}
{"Note: this research was produced in degraded mode (no live SERP data) -- keep specifics general, do not invent details to compensate." if research.degraded_mode else ""}"""
        else:
            research_context = "No research brief available for this run -- write from the outline only, keeping specifics general."

        entry_note = get_entry_requirement_note(brief.target_country)
        entry_context = (
            f"\n{entry_note}\n" if entry_note else ""
        )
        flight_facts_context = format_flight_facts_for_prompt(state.flight_route_facts)

        user_prompt = f"""Write the full article body in Markdown, following this \
approved outline exactly.

Today's actual date: {today} (if you mention a "last updated" date, a year in a \
title, or any recency claim, use this real date -- never guess or default to an \
older one from memory).
{entry_context}
{flight_facts_context}
Title: {outline.chosen_title}
Meta description: {outline.meta_description}
Language: {brief.language}
Business goal: {brief.business_goal or "not specified"}
CTA approach: {outline.cta_notes or "not specified"}

{research_context}

Sections to write (in this order, matching these headings):
{sections_text}

FAQs to include near the end:
{faqs_text}

Return the `body_markdown` field as the complete article starting from the \
first H2 (do not repeat the H1/title inside the body). Include a natural, \
non-pushy call-to-action consistent with the business goal. Set `word_count` \
to the actual word count of body_markdown."""

        system_prompt = _SYSTEM_PROMPT
        if brief.content_format == "structured":
            system_prompt += "\n\n" + _STRUCTURED_WRITER_SPEC

        draft = deps.llm.generate_structured(system_prompt, user_prompt, Draft)
        state.draft = draft
        return state