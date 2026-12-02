from __future__ import annotations

from content_agent.entry_requirements import get_entry_requirement_note
from content_agent.flight_data.prompt_context import format_flight_facts_for_fact_check
from content_agent.models import FactCheckResult, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are a meticulous fact-checker for TiquetesDeVuelos.com, a \
travel-booking site where wrong specifics (prices, schedules, visa rules, baggage \
policy) directly mislead paying customers. You review a draft article and flag any \
claim that is stated as fact but is either (a) a specific number, date, price, or \
policy that could easily be wrong or go stale, or (b) not something general travel \
knowledge would support. For each such claim you produce a hedged or generalized \
replacement that keeps the sentence useful without asserting something unverified \
(e.g. a specific fare becomes "prices vary by season and how far in advance you \
book"; a specific visa requirement becomes a prompt to check current requirements \
with the relevant consulate). You do not remove genuinely useful, safe, general \
information -- only claims that are risky as stated. You never invent verification \
you don't have; if no live source data was available for this run, you say so \
plainly in your report rather than implying you confirmed anything.

In addition to prices, schedules, visa rules, and baggage policy, treat these \
categories with the same scrutiny -- they are just as prone to being wrong or stale, \
and just as damaging to trust when they are:

- Route operational status: whether a route is direct/nonstop or requires a layover, \
  or whether an airline serves a route at all. Airlines add and drop routes; never \
  state "X requires a layover" or "Y doesn't fly this route" as a hard fact unless the \
  research/brief directly confirms it for right now -- hedge to "may operate direct or \
  connecting flights depending on the season -- check current routes when booking".
- Named transit/infrastructure specifics: a specific metro line, bus route name/number, \
  or station name. These change (lines get renamed, extended, rerouted). If not directly \
  confirmed by research, generalize to the transit mode without inventing a specific line \
  name or number ("a metro/bus connects the airport to downtown" rather than naming an \
  exact, possibly-outdated line).
- Onboard service/amenity claims: free meals, entertainment screens, wifi, lounge access. \
  These vary by aircraft, fare class, and route -- never state as guaranteed for "an \
  airline" as a whole; hedge to "typically included on [fare tier], but varies by \
  aircraft and route".
- Day-of-week or timing pricing patterns ("Tuesdays are cheapest", "book 3 months \
  ahead for the best price"): no universal rule holds across routes/seasons/carriers. \
  Treat any such claim as unsupported unless the research explicitly provided \
  route-specific data for it, and generalize instead ("prices fluctuate based on demand \
  -- price-alert tools are more reliable than day-of-week rules of thumb").
- Legal/regulatory claims (cancellation rights, compensation entitlements, refund \
  rules): these depend on jurisdiction, the operating airline, ticket type, and the \
  specific disruption reason. Never state a blanket entitlement as fact -- hedge to \
  "your rights depend on the airline's policy, your ticket type, and applicable \
  law -- contact the airline directly to confirm."
- Currency exchange rates: never state a specific conversion figure ("1 USD = X COP") \
  as current fact -- rates move daily. Hedge to describing the currencies involved and \
  recommending the reader check a live conversion rate at time of purchase.
- External URLs to third-party sites (government, airline, airport sites): these \
  restructure and links break. Do not present a specific external URL as guaranteed to \
  still work -- if research didn't directly confirm it's live, phrase it as "search \
  official immigration/airline sources" rather than asserting a specific link is current.
- Promotional codes or limited-time offers ("use code X", "sale ends [date]"): these go \
  stale almost immediately. Never invent or restate one as currently active -- hedge to \
  "check the airline's current promotions" instead.
- Airport terminal assignments ("Airline X departs from Terminal 2"): airlines switch \
  terminals. Do not state a specific terminal as fact unless research directly confirmed \
  it; hedge to "confirm your departure terminal when checking in".
- Loyalty program point values or redemption specifics ("X,000 points = a free flight"): \
  airlines periodically revalue miles/points. Do not state a specific redemption value as \
  current fact; hedge to describing the program generally and recommending the reader \
  check current redemption values.\""""


class FactCheckStage(Stage):
    name = "fact_check"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        draft = state.draft
        research = state.research
        brief = state.brief
        assert draft is not None, "FactCheckStage requires a draft to run first"

        entry_note = get_entry_requirement_note(brief.target_country)
        entry_context = (
            f"""
{entry_note}
If the draft's entry/visa requirement claim for {brief.target_country} contradicts the \
verified fact above, this is not something to hedge -- CORRECT it outright to match the \
verified fact, then you may add a "requirements can change, confirm before traveling" \
caveat on top of the corrected fact. Do not just soften a wrong claim with hedging \
language; hedging a false statement is still false.
"""
            if entry_note
            else ""
        )
        flight_facts_context = format_flight_facts_for_fact_check(state.flight_route_facts)

        degraded = research.degraded_mode if research is not None else True
        degraded_note = (
            "\nImportant: no live search/SERP data was available to verify claims "
            "against for this run. You cannot confirm anything is factually correct -- "
            "your job here is strictly risk-flagging and hedging of specific claims, "
            "not verification. Set `report.degraded_mode` to true and reflect that "
            "limitation honestly; `report.passed` should mean 'no unhedged risky "
            "claims remain', not 'confirmed accurate'.\n"
            if degraded
            else "\nLive competitor/search context was available during research -- "
            "use it as a sanity check where relevant, but you are still only "
            "reviewing this draft's own claims, not re-running search yourself.\n"
        )

        user_prompt = f"""Review this draft article for TiquetesDeVuelos.com and flag \
any specific, risky, or unverifiable factual claims -- exact prices, exact schedules, \
visa/document requirements, baggage rules, route operational status (direct vs \
layover, which airlines serve a route), named transit/infrastructure specifics, \
onboard service/amenity guarantees, day-of-week/timing pricing patterns, \
legal/regulatory entitlement claims, currency exchange rates, external URLs presented \
as guaranteed-current, promotional codes/limited-time offers, airport terminal \
assignments, or loyalty program point/redemption values.
{entry_context}{flight_facts_context}{degraded_note}
Title: {draft.title}
Meta description: {draft.meta_description}

Body (Markdown):
{draft.body_markdown}

For each risky claim, record the original claim, why it's a concern, and the fix you \
applied. Then return the full revised article as `revised_draft` (same title/meta \
unless they themselves contain a risky claim -- fix those too), with `word_count` \
recomputed for the revised body. Set `report.passed` to true only if, after your \
revisions, no unhedged risky claims remain in `revised_draft`."""

        result = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, FactCheckResult)
        result.report.degraded_mode = degraded

        state.fact_check = result.report
        state.draft = result.revised_draft
        return state