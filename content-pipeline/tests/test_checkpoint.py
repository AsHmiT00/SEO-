from __future__ import annotations

import pytest

from content_agent.checkpoint import CheckpointStore
from content_agent.models import ContentBrief, RunState


def make_state(run_id="abc123") -> RunState:
    return RunState(
        run_id=run_id,
        brief=ContentBrief(
            topic="Flights Buenos Aires to Lima",
            target_keyword="vuelos buenos aires a lima",
            page_type="route_landing_page",
            target_country="Argentina",
        ),
    )


def test_save_and_load_round_trip(tmp_path):
    store = CheckpointStore(tmp_path)
    state = make_state()
    store.save(state)

    loaded = store.load(state.run_id)
    assert loaded.run_id == state.run_id
    assert loaded.brief.target_keyword == state.brief.target_keyword


def test_load_missing_run_raises(tmp_path):
    store = CheckpointStore(tmp_path)
    with pytest.raises(FileNotFoundError):
        store.load("does-not-exist")


def test_list_run_ids(tmp_path):
    store = CheckpointStore(tmp_path)
    store.save(make_state("run-a"))
    store.save(make_state("run-b"))
    assert store.list_run_ids() == ["run-a", "run-b"]


def test_save_is_atomic_no_partial_file_left(tmp_path):
    store = CheckpointStore(tmp_path)
    state = make_state()
    store.save(state)
    assert not (tmp_path / f"{state.run_id}.json.tmp").exists()
    assert (tmp_path / f"{state.run_id}.json").exists()
