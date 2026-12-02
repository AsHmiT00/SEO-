from __future__ import annotations

from pathlib import Path

from content_agent.models import RunState


class CheckpointStore:
    """Persists RunState to a JSON file per run_id. This is deliberately not
    a database: for a single-user, locally-hosted tool, one JSON file per
    run is easier to inspect, diff, back up, and debug than a SQLite row,
    and it's exactly as durable as the filesystem it sits on."""

    def __init__(self, base_dir: Path | str):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, run_id: str) -> Path:
        return self.base_dir / f"{run_id}.json"

    def exists(self, run_id: str) -> bool:
        return self._path(run_id).exists()

    def save(self, state: RunState) -> None:
        path = self._path(state.run_id)
        tmp_path = path.with_suffix(".json.tmp")
        tmp_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
        tmp_path.replace(path)  # atomic on POSIX -- avoids truncated checkpoints on crash

    def load(self, run_id: str) -> RunState:
        path = self._path(run_id)
        if not path.exists():
            raise FileNotFoundError(f"No checkpoint found for run_id={run_id!r} in {self.base_dir}")
        return RunState.model_validate_json(path.read_text(encoding="utf-8"))

    def list_run_ids(self) -> list[str]:
        return sorted(p.stem for p in self.base_dir.glob("*.json"))
