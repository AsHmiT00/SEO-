from __future__ import annotations

import json
from typing import Dict, List, Type, TypeVar

import pytest
from pydantic import BaseModel

from content_agent.config import Settings
from content_agent.llm.base import LLMProvider
from content_agent.research.base import SearchAdapter
from content_agent.stages.base import Dependencies

T = TypeVar("T", bound=BaseModel)


class FakeLLMProvider(LLMProvider):
    """Returns pre-scripted responses keyed by response_model name, so each
    stage test controls exactly what "the model said" without hitting a
    real API. Supports scripting a failure on the Nth call to test
    checkpoint/resume behavior."""

    def __init__(self, responses: Dict[str, dict], fail_on_call: int | None = None):
        super().__init__(max_retries=1)
        self.responses = responses
        self.fail_on_call = fail_on_call
        self.call_count = 0

    def _complete(self, system: str, user: str) -> str:  # pragma: no cover - unused, we override generate_structured
        raise NotImplementedError

    def generate_structured(self, system: str, user: str, response_model: Type[T]) -> T:
        self.call_count += 1
        if self.fail_on_call is not None and self.call_count == self.fail_on_call:
            raise RuntimeError("Simulated transient LLM failure")
        payload = self.responses[response_model.__name__]
        return response_model.model_validate(payload)


class FakeSearchAdapter(SearchAdapter):
    def __init__(self, results: List | None = None):
        self._results = results or []

    def search(self, query: str, num_results: int = 10):
        return self._results


@pytest.fixture
def fake_settings(tmp_path) -> Settings:
    return Settings(
        llm_provider="anthropic",
        anthropic_api_key="test-key",
        runs_dir=str(tmp_path / "runs"),
        _env_file=None,  # don't read a real .env during tests
    )


@pytest.fixture
def canned_responses() -> Dict[str, dict]:
    return {
        "ResearchBrief": {
            "primary_keyword": "vuelos buenos aires a lima",
            "secondary_keywords": ["pasajes baratos lima", "vuelos directos lima"],
            "search_intent": "transactional",
            "entities": ["Buenos Aires", "Lima", "Aeroparque", "Jorge Chavez"],
            "competitor_summary": "Competitors list schedules and prices with thin content.",
            "content_gaps": ["No guidance on visa/documents", "No seasonal price trends"],
            "degraded_mode": False,
        },
        "ContentOutline": {
            "title_options": ["Vuelos de Buenos Aires a Lima", "Pasajes BA-Lima", "BA a Lima: Guia"],
            "chosen_title": "Vuelos de Buenos Aires a Lima: Guia Completa",
            "meta_description": "Encuentra vuelos de Buenos Aires a Lima con horarios actualizados, precios competitivos, aerolineas disponibles y consejos utiles para tu viaje.",
            "slug": "vuelos-buenos-aires-lima",
            "sections": [
                {"heading": "Rutas y aerolineas disponibles", "level": 2, "key_points": ["Aerolineas", "Frecuencia"]},
                {"heading": "Precios y mejor epoca para volar", "level": 2, "key_points": ["Temporada baja", "Temporada alta"]},
            ],
            "faqs": ["Cuanto dura el vuelo?", "Necesito visa?"],
            "cta_notes": "Boton de busqueda de vuelos al final de cada seccion clave.",
        },
        "Draft": {
            "title": "Vuelos de Buenos Aires a Lima: Guia Completa",
            "meta_description": "Encuentra vuelos de Buenos Aires a Lima con horarios actualizados, precios competitivos, aerolineas disponibles y consejos utiles para tu viaje.",
            "body_markdown": "## Rutas y aerolineas disponibles\n\nContenido de ejemplo.\n",
            "word_count": 6,
        },
        "FactCheckResult": {
            "report": {
                "issues": [
                    {
                        "claim": "El vuelo cuesta exactamente 350 dolares.",
                        "concern": "Specific fare stated as fact without a live source.",
                        "fix_applied": "Generalized to 'los precios varian segun temporada y anticipacion'.",
                    }
                ],
                "passed": True,
                "degraded_mode": False,
            },
            "revised_draft": {
                "title": "Vuelos de Buenos Aires a Lima: Guia Completa",
                "meta_description": "Encuentra vuelos de Buenos Aires a Lima con horarios actualizados, precios competitivos, aerolineas disponibles y consejos utiles para tu viaje.",
                "body_markdown": "## Rutas y aerolineas disponibles\n\nContenido revisado sin afirmaciones riesgosas.\n",
                "word_count": 7,
            },
        },
        "OptimizationResult": {
            "report": {
                "seo_checks": [
                    {"check": "Primary keyword in title", "passed": True, "fix_applied": None},
                    {"check": "Meta description length 120-160 chars", "passed": True, "fix_applied": None},
                ],
                "geo_checks": [
                    {
                        "check": "Sections lead with a direct, quotable answer",
                        "passed": False,
                        "fix_applied": "Added a one-sentence direct answer at the top of each section.",
                    }
                ],
                "aeo_checks": [
                    {
                        "check": "FAQ answers are concise and self-contained",
                        "passed": True,
                        "fix_applied": None,
                    }
                ],
                "summary": "Tightened section openings for AI answer engines; SEO and AEO already passed.",
            },
            "revised_draft": {
                "title": "Vuelos de Buenos Aires a Lima: Guia Completa",
                "meta_description": "Encuentra vuelos de Buenos Aires a Lima con horarios actualizados, precios competitivos, aerolineas disponibles y consejos utiles para tu viaje.",
                "body_markdown": "## Rutas y aerolineas disponibles\n\nHay vuelos directos e indirectos entre ambas ciudades. Contenido revisado.\n",
                "word_count": 10,
            },
        },
        "ImagePromptSet": {
            "hero_image": {
                "placement": "hero",
                "prompt": "Wide shot of a modern airport departure hall at golden hour, "
                "travelers with rolling suitcases walking toward gates, warm natural light, "
                "no visible airline branding or logos.",
                "alt_text": "Travelers walking through an airport departure hall at sunset",
                "style_notes": "Warm golden-hour palette, wide-angle, uncluttered composition",
            },
            "section_images": [
                {
                    "placement": "Rutas y aerolineas disponibles",
                    "prompt": "Aircraft silhouette climbing into a clear blue sky above a "
                    "generic South American city skyline, no visible tail livery or logos.",
                    "alt_text": "Aircraft departing over a South American city skyline",
                    "style_notes": "Cool blue sky tones, clean horizon line, matches hero framing",
                }
            ],
            "notes": "Skipped an image for the FAQ section; nothing to usefully depict there.",
        },
        "InternalLinkingSchemaResult": {
            "internal_linking": {
                "suggestions": [
                    {
                        "anchor_text": "guia del aeropuerto Jorge Chavez",
                        "placement": "Rutas y aerolineas disponibles",
                        "target_topic": "Lima Jorge Chavez airport guide",
                        "suggested_slug": "guia-aeropuerto-jorge-chavez-lima",
                    }
                ],
                "notes": None,
                "degraded_mode": True,
            },
            "schema_markup": {
                "schema_types": ["Article", "BreadcrumbList"],
                "json_ld": "{\"@context\": \"https://schema.org\", \"@graph\": []}",
            },
            "revised_draft": {
                "title": "Vuelos de Buenos Aires a Lima: Guia Completa",
                "meta_description": "Encuentra vuelos de Buenos Aires a Lima con horarios actualizados, precios competitivos, aerolineas disponibles y consejos utiles para tu viaje.",
                "body_markdown": "## Rutas y aerolineas disponibles\\n\\nHay vuelos directos e indirectos. Ver [guia del aeropuerto Jorge Chavez](/guia-aeropuerto-jorge-chavez-lima).\\n",
                "word_count": 12,
            },
        },
        "CompetitorAnalysis": {
            "common_patterns": [
                "All competitors list direct and indirect flight options",
                "They emphasize price comparisons",
            ],
            "unique_selling_points": [
                {"url": "https://example.com/1", "usp": "Lowest price guarantee"},
                {"url": "https://example.com/2", "usp": "Best schedule flexibility"},
            ],
            "content_gaps": [
                "No detailed airport transfer info",
                "Lack of seasonal price trend analysis",
            ],
            "structural_patterns": [
                "H2 for each airline, followed by H3 for schedules",
                "FAQ section at the bottom",
            ],
            "key_entities": ["Aeroparque", "Jorge Chavez", "LATAM", "Avianca"],
            "differentiation_strategy": "Focus on hidden fees and baggage policies, which competitors gloss over.",
            "degraded_mode": False,
            "notes": None,
        },
        "EEATReport": {
            "experience_signals": [
                "Practical packing tips for the route",
                "Mentions of recent personal travel",
            ],
            "expertise_signals": [
                "Cites official airline statistics",
                "Uses current on‑time performance data",
            ],
            "authority_signals": [
                "References partnerships with travel associations",
                "Includes a link to a government travel advisory",
            ],
            "trustworthiness_signals": [
                "Clear disclaimer about booking fees",
                "Transparent about affiliate links",
            ],
            "missing_signals": [
                "No author bio",
                "Could mention years of site operation",
            ],
            "revised_draft": {
                "title": "Vuelos de Buenos Aires a Lima: Guía Completa",
                "meta_description": "Encuentra vuelos de Buenos Aires a Lima con horarios actualizados, precios competitivos, aerolíneas disponibles y consejos útiles para tu viaje.",
                "body_markdown": "## Rutas y aerolíneas disponibles\n\nContenido mejorado con señales EEAT.",
                "word_count": 8,
            },
            "notes": "Added author bio and site experience section.",
        },
        "QAReport": {
            "issues_found": [
                {"issue": "Missing keyword in H2", "fix_applied": "Added 'vuelos' to the first H2"},
                {"issue": "Meta description too short", "fix_applied": "Expanded meta description to 150 chars"},
            ],
            "passed": True,
            "revised_draft": {
                "title": "Vuelos de Buenos Aires a Lima: Guía Completa",
                "meta_description": "Encuentra vuelos de Buenos Aires a Lima con horarios actualizados, precios competitivos, aerolíneas disponibles y consejos útiles para tu viaje.",
                "body_markdown": "## Rutas y aerolíneas disponibles\n\nContenido revisado y corregido.",
                "word_count": 9,
            },
            "notes": "All QA checks passed after fixes.",
        },
        "HumanizedResult": {
            "changes_summary": "Rewrote sentences for more natural flow, removed clichés, and added varied transitions.",
            "revised_draft": {
                "title": "Vuelos de Buenos Aires a Lima: Guía Completa",
                "meta_description": "Encuentra vuelos de Buenos Aires a Lima con horarios actualizados, precios competitivos, aerolíneas disponibles y consejos útiles para tu viaje.",
                "body_markdown": "## Rutas y aerolíneas disponibles\n\n¿Buscas vuelos de Buenos Aires a Lima? Tenemos toda la info que necesitas. Hay vuelos directos e indirectos, y las aerolíneas más populares son LATAM y Avianca. Los precios varían según la temporada, pero con un poco de anticipación puedes conseguir buenas ofertas.",
                "word_count": 12,
            },
        },
    }


@pytest.fixture
def deps_factory(fake_settings, canned_responses):
    def _make(fail_on_call: int | None = None) -> Dependencies:
        return Dependencies(
            llm=FakeLLMProvider(canned_responses, fail_on_call=fail_on_call),
            search=FakeSearchAdapter(),
            settings=fake_settings,
        )

    return _make