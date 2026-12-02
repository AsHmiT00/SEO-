from __future__ import annotations

from unittest.mock import MagicMock, patch

import httpx
import pytest

from content_agent.config import Settings
from content_agent.research.base import NoOpSearchAdapter
from content_agent.research.factory import get_search_adapter
from content_agent.research.serper_adapter import SerperAdapter


def _settings(**overrides) -> Settings:
    base = dict(_env_file=None)
    base.update(overrides)
    return Settings(**base)


def _fake_response(payload: dict, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload
    if status_code >= 400:
        resp.raise_for_status.side_effect = httpx.HTTPStatusError(
            "error", request=MagicMock(), response=resp
        )
    else:
        resp.raise_for_status.return_value = None
    return resp


def test_factory_returns_noop_when_unconfigured():
    adapter = get_search_adapter(_settings(search_provider=None, search_api_key=None))
    assert isinstance(adapter, NoOpSearchAdapter)


def test_factory_wires_serper_when_configured():
    adapter = get_search_adapter(_settings(search_provider="serper", search_api_key="test-key"))
    assert isinstance(adapter, SerperAdapter)


def test_factory_raises_on_unknown_provider():
    with pytest.raises(ValueError, match="Unknown search_provider"):
        get_search_adapter(_settings(search_provider="not-a-real-provider", search_api_key="key"))


def test_serper_adapter_maps_organic_results():
    payload = {
        "organic": [
            {"title": "Vuelos BA a Lima - Aerolineas", "link": "https://example.com/a", "snippet": "Encuentra vuelos..."},
            {"title": "Guia de vuelos", "link": "https://example.com/b", "snippet": "Todo sobre rutas..."},
        ]
    }
    adapter = SerperAdapter(api_key="test-key")
    with patch("content_agent.research.serper_adapter.httpx.post", return_value=_fake_response(payload)) as mock_post:
        results = adapter.search("vuelos buenos aires a lima", num_results=10)

    assert mock_post.call_count == 1
    _, kwargs = mock_post.call_args
    assert kwargs["headers"]["X-API-KEY"] == "test-key"
    assert kwargs["json"] == {"q": "vuelos buenos aires a lima", "num": 10}

    assert len(results) == 2
    assert results[0].title == "Vuelos BA a Lima - Aerolineas"
    assert results[0].url == "https://example.com/a"
    assert results[0].snippet == "Encuentra vuelos..."


def test_serper_adapter_skips_malformed_entries():
    payload = {"organic": [{"title": "No link here", "snippet": "..."}, {"link": "https://example.com/c"}]}
    adapter = SerperAdapter(api_key="test-key")
    with patch("content_agent.research.serper_adapter.httpx.post", return_value=_fake_response(payload)):
        results = adapter.search("query")

    assert results == []


def test_serper_adapter_raises_on_http_error_rather_than_returning_empty():
    adapter = SerperAdapter(api_key="bad-key")
    with patch(
        "content_agent.research.serper_adapter.httpx.post",
        return_value=_fake_response({}, status_code=401),
    ):
        with pytest.raises(httpx.HTTPStatusError):
            adapter.search("query")
