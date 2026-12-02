from __future__ import annotations

from pathlib import Path

from loguru import logger

from content_agent.flight_data.cache import FlightDataCache
from content_agent.flight_data.factory import get_flight_schedule_adapter
from content_agent.models import FlightRouteFacts, RunState
from content_agent.stages.base import Dependencies, Stage


class FlightScheduleStage(Stage):
    """Fetches real, confirmed nonstop-flight facts (airlines, flight
    numbers, scheduled duration) for the brief's origin/destination airport
    pair, if given. Deliberately narrow in scope -- see flight_data/base.py
    for exactly what this does and doesn't confirm. Never touches price.

    Cache-first: a route's facts are reused for
    `settings.flight_cache_ttl_days` (default 30) before being re-fetched,
    to stay well inside the free-tier monthly request quota. This stage
    makes at most one live API call per route per run, and only when the
    cache is missing or stale -- see flight_data/cache.py.

    Constructs its own adapter/cache directly from `deps.settings` rather
    than through `Dependencies`, matching how InternalLinkingSchemaStage
    owns its WebsiteDiscovery helper -- this data is only used by this
    stage (plus the outline/writer/fact-check stages reading its output off
    `state`), so there's no reason to grow the shared Dependencies contract
    for it.
    """

    name = "flight_schedule"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        brief = state.brief
        origin = brief.origin_iata
        destination = brief.destination_iata

        if not origin or not destination:
            # No route given -- most page types (destination guides, blog
            # posts, FAQ pages) have no single origin/destination pair to
            # look up. Not an error, just nothing to fetch.
            state.flight_route_facts = FlightRouteFacts(degraded_mode=True, source="none")
            return state

        cache = FlightDataCache(
            base_dir=Path(deps.settings.flight_data_cache_dir),
            ttl_days=deps.settings.flight_cache_ttl_days,
        )

        cached = cache.get_if_fresh(origin, destination)
        if cached is not None:
            logger.info(
                f"Using cached flight-schedule data for {origin}-{destination} "
                f"(fetched {cached.fetched_at.isoformat()}, within "
                f"{deps.settings.flight_cache_ttl_days}-day TTL) -- no API call made."
            )
            state.flight_route_facts = cached
            return state

        adapter = get_flight_schedule_adapter(deps.settings)
        try:
            facts = adapter.get_direct_flights(origin, destination)
        except Exception as e:
            # Same philosophy as ResearchStage/SearchAdapter: a real API
            # failure should surface as a degraded run, never as fabricated
            # flight data standing in for a failed call.
            logger.warning(f"Flight-schedule fetch failed for {origin}-{destination}: {e}")
            facts = FlightRouteFacts(
                origin_iata=origin,
                destination_iata=destination,
                degraded_mode=True,
                source="none",
                notes=f"Live fetch failed: {e}",
            )

        if not facts.degraded_mode:
            cache.save(facts)

        state.flight_route_facts = facts
        return state