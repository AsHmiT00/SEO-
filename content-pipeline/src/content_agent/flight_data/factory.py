from __future__ import annotations

from loguru import logger

from content_agent.config import Settings
from content_agent.flight_data.base import FlightScheduleAdapter, NoOpFlightScheduleAdapter


def get_flight_schedule_adapter(settings: Settings) -> FlightScheduleAdapter:
    if not settings.aviationstack_api_key:
        logger.warning(
            "No aviationstack_api_key configured. FlightScheduleStage will run "
            "in degraded mode (no confirmed direct-flight data; writer/fact-check "
            "fall back to their existing hedge-based treatment of route/schedule "
            "claims). Set AVIATIONSTACK_API_KEY in .env once you have a key."
        )
        return NoOpFlightScheduleAdapter()

    from content_agent.flight_data.aviationstack_adapter import AviationstackAdapter

    return AviationstackAdapter(api_key=settings.aviationstack_api_key)