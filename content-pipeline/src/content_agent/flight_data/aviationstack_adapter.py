"""Aviationstack `/v1/flights` real-time flights endpoint, filtered by
`dep_iata`/`arr_iata` -- deliberately NOT the `/v1/routes` endpoint, which
is gated behind a paid Basic Plan and returns a 403 (`function_access_restricted`)
on a free key.

Each record `/v1/flights?dep_iata=X&arr_iata=Y` returns is, by construction,
a single nonstop leg from X to Y -- the endpoint matches flights whose
departure and arrival airports are exactly the ones given; it does not
synthesize or return connecting itineraries. That matches this adapter's
promised scope exactly: confirmed nonstop flights only, with real airline
names, flight numbers, and scheduled times. No price data is requested or
returned by this endpoint at all.

Free plan: 100 requests/month. Callers MUST cache results (see
flight_data/cache.py) -- this adapter performs no caching of its own and
will happily burn quota if called on every run.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional, Set

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from content_agent.flight_data.base import FlightScheduleAdapter
from content_agent.models import DirectFlightObservation, FlightRouteFacts

_ENDPOINT = "https://api.aviationstack.com/v1/flights"

# Aviationstack's /v1/flights can return schedule records for airlines that
# no longer actually operate (their data isn't reliably purged when an
# airline stops flying a route). A flight record dated more than this many
# days in the past is treated as too stale to trust as "currently flying"
# and is dropped. 14 days comfortably covers the endpoint's normal
# recent/near-term schedule window without letting long-dead records through.
_MAX_FLIGHT_AGE_DAYS = 14

_RETRYABLE_ERRORS = (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError)


def _parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


class AviationstackAdapter(FlightScheduleAdapter):
    def __init__(self, api_key: str, timeout: float = 15.0):
        self._api_key = api_key
        self._timeout = timeout

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    )
    def get_direct_flights(self, origin_iata: str, destination_iata: str) -> FlightRouteFacts:
        origin_iata = origin_iata.upper()
        destination_iata = destination_iata.upper()

        response = httpx.get(
            _ENDPOINT,
            params={
                "access_key": self._api_key,
                "dep_iata": origin_iata,
                "arr_iata": destination_iata,
                "limit": 100,
            },
            timeout=self._timeout,
        )
        # Deliberately raise rather than silently return an empty result on
        # a real API error (bad key, quota exhausted, plan restriction) --
        # an empty observation list means "no nonstop flights found this
        # query", not "the call failed". A failed call should surface as a
        # failed stage (checkpointed, resumable), same reasoning as
        # SerperAdapter.
        response.raise_for_status()
        payload = response.json()

        if "error" in payload:
            # Aviationstack can return HTTP 200 with an error envelope
            # instead of a non-2xx status for some error types -- treat it
            # the same as a hard failure rather than an empty-but-valid result.
            err = payload["error"]
            raise RuntimeError(
                f"Aviationstack API error: {err.get('code')} - {err.get('message')}"
            )

        observations: List[DirectFlightObservation] = []
        airlines: Set[str] = set()

        cutoff = datetime.now(timezone.utc).date() - timedelta(days=_MAX_FLIGHT_AGE_DAYS)

        for item in payload.get("data", []):
            departure = item.get("departure") or {}
            arrival = item.get("arrival") or {}
            airline = item.get("airline") or {}
            flight = item.get("flight") or {}

            airline_name = airline.get("name")
            if not airline_name:
                # Can't attribute this record to a real airline -- skip it
                # rather than guessing or leaving a blank name in the table.
                continue

            # Codeshare filter: Aviationstack lists the same physical flight
            # once per marketing/reseller airline code, each pointing back
            # at the same operating flight via `flight.codeshared`. Counting
            # every one of those as a distinct airline is what inflates a
            # 4-operator route into a reported 10 -- so only keep records
            # where this airline is the actual operator (codeshared absent).
            if flight.get("codeshared"):
                continue

            # Recency filter: a schedule record whose flight_date is older
            # than the cutoff isn't trustworthy evidence the airline is
            # still flying the route today (Aviationstack doesn't reliably
            # purge stale/discontinued-airline records from this endpoint).
            flight_date_str = item.get("flight_date")
            if flight_date_str:
                try:
                    flight_date = datetime.fromisoformat(flight_date_str).date()
                except ValueError:
                    flight_date = None
                if flight_date and flight_date < cutoff:
                    continue

            dep_scheduled = _parse_iso(departure.get("scheduled"))
            arr_scheduled = _parse_iso(arrival.get("scheduled"))
            duration_minutes = None
            if dep_scheduled and arr_scheduled and arr_scheduled > dep_scheduled:
                duration_minutes = int((arr_scheduled - dep_scheduled).total_seconds() // 60)

            observations.append(
                DirectFlightObservation(
                    airline_name=airline_name,
                    airline_iata=airline.get("iata"),
                    flight_number=flight.get("iata") or flight.get("number"),
                    scheduled_departure=dep_scheduled,
                    scheduled_arrival=arr_scheduled,
                    duration_minutes=duration_minutes,
                )
            )
            airlines.add(airline_name)

        return FlightRouteFacts(
            origin_iata=origin_iata,
            destination_iata=destination_iata,
            direct_flights_confirmed=len(observations) > 0,
            observations=observations,
            distinct_airlines=sorted(airlines),
            degraded_mode=False,
            source="aviationstack",
            fetched_at=datetime.now(timezone.utc),
        )