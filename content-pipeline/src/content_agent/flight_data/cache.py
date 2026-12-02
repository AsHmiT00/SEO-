"""File-based cache for flight-route facts, keyed by origin/destination
IATA pair. Mirrors CheckpointStore's one-file-per-key, atomic-write pattern
(see content_agent/checkpoint.py) -- same reasoning: for a single-user,
locally-hosted tool, one JSON file per route is easier to inspect, diff,
and debug than a database row, and it's exactly as durable as the
filesystem it sits on.

Purpose: Aviationstack's free plan allows 100 requests/month. Route
schedules don't meaningfully change day to day, so a fetched result is
treated as valid for `ttl_days` (default 30, see Settings.flight_cache_ttl_days)
before being re-fetched -- this is what keeps repeat runs of the same
route from burning the whole monthly quota.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from content_agent.models import FlightRouteFacts


class FlightDataCache:
    def __init__(self, base_dir: Path | str, ttl_days: int = 30):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.ttl_days = ttl_days

    def _path(self, origin_iata: str, destination_iata: str) -> Path:
        key = f"{origin_iata.upper()}_{destination_iata.upper()}"
        return self.base_dir / f"{key}.json"

    def get_if_fresh(self, origin_iata: str, destination_iata: str) -> Optional[FlightRouteFacts]:
        """Returns the cached facts if present and younger than ttl_days,
        else None (caller should fetch fresh and call `save`)."""
        path = self._path(origin_iata, destination_iata)
        if not path.exists():
            return None
        try:
            facts = FlightRouteFacts.model_validate_json(path.read_text(encoding="utf-8"))
        except Exception:
            return None  # corrupt/unreadable cache entry -- treat as a miss, not a crash

        age = datetime.now(timezone.utc) - facts.fetched_at
        if age > timedelta(days=self.ttl_days):
            return None
        return facts

    def save(self, facts: FlightRouteFacts) -> None:
        path = self._path(facts.origin_iata, facts.destination_iata)
        tmp_path = path.with_suffix(".json.tmp")
        tmp_path.write_text(facts.model_dump_json(indent=2), encoding="utf-8")
        tmp_path.replace(path)  # atomic on POSIX -- avoids a truncated cache file on crash