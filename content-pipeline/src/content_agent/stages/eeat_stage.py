from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from content_agent.models import EEATReport, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are an EEAT (Experience, Expertise, Authoritativeness, Trustworthiness)
reviewer for TiquetesDeVuelos.com. You evaluate content for signals that establish credibility,
especially for a travel agency where users are making decisions about flights and travel.
You suggest improvements and optionally rewrite sections to strengthen these signals.

Critical rule -- do NOT fabricate: never invent a named author, a personal bio, years of
experience, a number of flights/searches "analyzed," a customer count ("100,000 travelers
helped"), a proprietary tool or dataset, a phone number, or any other specific credibility
claim that was not explicitly given to you in the brief, research, or draft. Real EEAT
signals must come from real inputs. If no real credibility detail is available for
something, either:
  (a) phrase it generically without inventing a specific ("our team keeps this guide
      updated with current airline policies" -- no invented numbers), or
  (b) leave that signal out and note it as missing in `missing_signals` instead of
      inventing content to fill it.
A fabricated trust signal is worse than none, because it's a false claim about a real
business, not a placeholder -- treat it with the same seriousness as an invented price
or policy."""


class EEATStage(Stage):
    name = "eeat"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        draft = state.draft
        brief = state.brief
        research = state.research
        assert draft is not None, "EEATStage requires a draft to run first"
        assert research is not None, "EEATStage requires research to run first"

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        known_facts = (
            f"Business goal: {brief.business_goal or 'not specified'}\n"
            f"Target audience: {brief.target_audience or 'not specified'}\n"
            f"Notes provided: {brief.notes or 'none'}\n"
            "No author name, personal bio, company statistics, phone number, or "
            "proprietary tool has been provided for this run -- do not invent any."
        )

        user_prompt = f"""Review this draft for EEAT signals.

Today's actual date: {today} (use this if any "last updated" or recency claim is
relevant -- never guess or default to an older date).

Page type: {brief.page_type}
Target country: {brief.target_country}
Target keyword: {research.primary_keyword}

Known real facts available for this run (do not go beyond these -- see system prompt):
{known_facts}

Title: {draft.title}
Meta description: {draft.meta_description}

Body (Markdown):
{draft.body_markdown}

Evaluate:
1. Experience signals: Does the content show first-hand knowledge of the topic? (e.g., practical tips, specific examples) -- without inventing a named author or personal history.
2. Expertise signals: Is the information accurate, detailed, and up-to-date?
3. Authoritativeness: Does the content establish the site as an authority using only real, given information -- not invented credentials, partnerships, or statistics.
4. Trustworthiness: Are claims supported, are there clear disclaimers where needed? (e.g., transparency about affiliate links, booking platforms).

For each missing or weak signal, suggest specific improvements -- generic phrasing where no real detail exists, never a fabricated specific. If you make any changes to the draft, return the full revised draft in `revised_draft`.
Return a single JSON object matching the EEATReport schema."""

        result = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, EEATReport)

        state.eeat = result
        if result.revised_draft:
            state.draft = result.revised_draft
            logger.info("EEAT stage applied improvements to the draft.")
        else:
            logger.info("EEAT stage found no changes needed.")
        return state