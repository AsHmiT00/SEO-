"""Formats `FlightRouteFacts` into prompt text for the outline, writer, and
fact-check stages. Kept in one place so the scope caveats (see
flight_data/base.py) are worded identically everywhere -- these stages
should never drift into slightly different claims about what this data
does and doesn't confirm.

Nothing here ever mentions price: this data source has no pricing
endpoint, and price claims are untouched by this module -- they continue
through the existing hedge/placeholder rules regardless of what's
returned here.
"""

from __future__ import annotations

from typing import Optional

from content_agent.models import FlightRouteFacts

_SCOPE_CAVEAT = (
    "Scope of this data (read carefully): these are NONSTOP flights actually "
    "observed via a live query against this exact origin/destination pair, "
    "with real airline names, flight numbers, and scheduled times. This is "
    "NOT a complete list of every airline that ever serves the route "
    "(schedules vary by day) and it says NOTHING about connecting/stopover "
    "itineraries or prices. Do not state that these are the only airlines "
    "on the route, and do not invent connection details or prices -- keep "
    "any claim beyond what's listed here hedged as usual."
)


def format_flight_facts_for_prompt(facts: Optional[FlightRouteFacts]) -> str:
    """For the outline and writer stages: describes what's confirmed (or
    explicitly says nothing is), so the LLM has real numbers to use where
    available and a clear instruction to hedge where it doesn't."""

    if facts is None or facts.degraded_mode or not facts.origin_iata:
        return (
            "\nNo confirmed live flight-schedule data is available for this "
            "run's route (no route given, no API key configured, or the live "
            "fetch failed). Do not state specific flight numbers, confirmed "
            "nonstop status, or exact scheduled durations as verified fact -- "
            "fall back to general, hedged phrasing for route/schedule claims, "
            "as usual.\n"
        )

    if not facts.direct_flights_confirmed:
        return (
            f"\nA live flight-schedule query for {facts.origin_iata}-"
            f"{facts.destination_iata} found no confirmed nonstop flights this "
            f"run (checked {facts.fetched_at.date().isoformat()}). This does "
            "NOT mean no direct flights exist -- it means none were observed "
            "in this specific query. Do not state that the route has no "
            "direct flights; keep direct-vs-connecting claims hedged as "
            "usual, sourced from research/competitor data.\n"
        )

    lines = "\n".join(
        f"- {o.airline_name}"
        + (f" ({o.airline_iata})" if o.airline_iata else "")
        + (f", flight {o.flight_number}" if o.flight_number else "")
        + (
            f", scheduled duration ~{o.duration_minutes // 60}h {o.duration_minutes % 60}m"
            if o.duration_minutes
            else ""
        )
        for o in facts.observations
    )
    return f"""
VERIFIED FACT (from a live flight-schedule query, {facts.fetched_at.date().isoformat()}) \
-- confirmed NONSTOP flights on {facts.origin_iata}-{facts.destination_iata}:
{lines}

Use these real airlines, flight numbers, and durations directly wherever the \
outline/section calls for them (e.g. the Airlines table, route-in-figures \
duration and airline count). {_SCOPE_CAVEAT}
"""


def format_flight_facts_for_fact_check(facts: Optional[FlightRouteFacts]) -> str:
    """For the fact-check stage: only returns something when there's an
    actual ground truth to correct contradictions against. Mirrors
    entry_requirements.py's "correct outright, don't just hedge" pattern,
    but scoped strictly to the specific airlines/route confirmed nonstop --
    everything else (other airlines, connections) keeps normal hedging."""

    if (
        facts is None
        or facts.degraded_mode
        or not facts.origin_iata
        or not facts.direct_flights_confirmed
    ):
        return ""  # nothing confirmed to correct against -- normal hedge rules apply

    airlines = ", ".join(facts.distinct_airlines)
    return f"""
A live flight-schedule query verified these airlines operate CONFIRMED NONSTOP \
flights on {facts.origin_iata}-{facts.destination_iata} as of \
{facts.fetched_at.date().isoformat()}: {airlines}. If the draft contradicts this \
for these specific airlines/route (e.g. claims one of them doesn't fly this \
route, or states the route has no direct flights at all), CORRECT it outright \
to match the verified data rather than just hedging -- the same treatment as \
the entry-requirements ground truth above. Claims about OTHER airlines not in \
this list, connecting/stopover options, or ANY price, remain outside this \
verification and should keep their normal hedge treatment.
"""