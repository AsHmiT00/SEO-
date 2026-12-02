"""Interface for real flight-route data (which airlines actually operate a
given nonstop route, with real flight numbers and scheduled times).

An LLM's training data is not a reliable source for "does airline X fly
this route nonstop, and how long does it take" -- this is exactly the
class of fact that has shown up as invented or flip-flopping in past runs.
This module defines the contract; `NoOpFlightScheduleAdapter` is the only
implementation until a real API key is available.

Scope, deliberately narrow: an implementation only confirms NONSTOP flights
actually observed via a live query against a specific origin/destination
IATA pair. It must NOT enumerate every airline that ever serves the route
(schedules vary by day; an airline not flying on the query day won't
appear) and must say NOTHING about connecting/stopover itineraries --
reconstructing multi-leg routings from single-leg flight data would risk
inventing connections that don't actually exist. Consuming stages must
treat "no nonstop observed" as "not confirmed this run," never as "no
direct flights exist." Connecting-flight information and pricing stay
sourced from research/competitor data as before, hedged by fact-check as
before -- this module never supplies price data, by design.

To add a real provider, create `flight_data/<provider>_adapter.py`
implementing `FlightScheduleAdapter` and wire it in `flight_data/factory.py`.
No other file needs to change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from content_agent.models import FlightRouteFacts


class FlightScheduleAdapter(ABC):
    @abstractmethod
    def get_direct_flights(self, origin_iata: str, destination_iata: str) -> FlightRouteFacts:
        """Return real nonstop-flight observations for origin -> destination.
        Must raise rather than silently return fabricated data if the
        underlying API call fails."""


class NoOpFlightScheduleAdapter(FlightScheduleAdapter):
    """Placeholder used until a real flight-data API key is configured.

    Deliberately returns an empty, degraded-mode result rather than asking
    the LLM to invent plausible-looking flight schedules -- fabricated
    flight facts are worse than none, because they look credible while
    being wrong. FlightScheduleStage detects degraded_mode and tells the
    writer/fact-check to fall back to existing research/competitor-derived,
    fact-check-hedged claims instead.
    """

    def get_direct_flights(self, origin_iata: str, destination_iata: str) -> FlightRouteFacts:
        return FlightRouteFacts(
            origin_iata=origin_iata,
            destination_iata=destination_iata,
            direct_flights_confirmed=False,
            observations=[],
            distinct_airlines=[],
            degraded_mode=True,
            source="none",
        )