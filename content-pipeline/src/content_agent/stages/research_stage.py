from __future__ import annotations

from content_agent.models import ResearchBrief, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are a senior SEO researcher for TiquetesDeVuelos.com, a \
multilingual flight-booking and travel-information website. You analyze search \
intent, keywords, entities, and competitor content for travel pages (flight \
routes, airlines, destinations, airports, travel guides). You are precise, you \
do not invent statistics or claims you cannot support, and you flag uncertainty \
rather than hide it."""


class ResearchStage(Stage):
    name = "research"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        brief = state.brief
        search_results = deps.search.search(brief.target_keyword, num_results=10)
        degraded = len(search_results) == 0

        if degraded:
            serp_context = (
                "No live search results are available for this run (no SERP API "
                "configured yet). Base your research on general travel-SEO "
                "knowledge, but do not invent specific competitor URLs, titles, "
                "or claims -- describe patterns you'd expect for this keyword "
                "type instead of fabricated specifics."
            )
        else:
            lines = "\n".join(f"- {r.title} ({r.url}): {r.snippet}" for r in search_results)
            serp_context = f"Top search results for the target keyword:\n{lines}"

        user_prompt = f"""Content brief:
- Topic: {brief.topic}
- Target keyword: {brief.target_keyword}
- Page type: {brief.page_type}
- Target country: {brief.target_country}
- Language: {brief.language}
- Business goal: {brief.business_goal or "not specified"}
- Target audience: {brief.target_audience or "not specified"}

{serp_context}

Produce a research brief covering: primary/secondary keywords, search intent \
classification, relevant travel entities (airports, airlines, cities, currency, \
visa/document requirements if applicable), a summary of what competing pages \
typically cover for this kind of page, and specific content gaps this page \
could fill better than competitors."""

        research = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, ResearchBrief)
        research.degraded_mode = degraded

        state.research = research
        return state
