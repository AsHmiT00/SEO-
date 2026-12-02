"""Single source of truth for configuration.

All values are overridable via a local `.env` file (see `.env.example`) or
real environment variables. Nothing else in the codebase should read
`os.environ` directly -- go through `get_settings()`.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- LLM provider -------------------------------------------------
    llm_provider: Literal["anthropic", "openai", "groq", "deepseek", "gemini"] = "anthropic"

    anthropic_api_key: Optional[str] = None
    anthropic_model: str = "claude-sonnet-5"

    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4.1"

    # Groq: free, no-credit-card tier, OpenAI-compatible -- useful for
    # testing the pipeline end-to-end before your Anthropic/OpenAI key
    # arrives. Swap llm_provider back to "anthropic" or "openai" later;
    # no other code changes needed.
    groq_api_key: Optional[str] = None
    groq_model: str = "llama-3.3-70b-versatile"
    groq_base_url: str = "https://api.groq.com/openai/v1"

    # DeepSeek: OpenAI-compatible, priced far below every other provider
    # here -- a real option to run on day-to-day, not just a free stopgap.
    # Default model is the explicit v4-flash ID, not the legacy
    # deepseek-chat/deepseek-reasoner aliases (deprecated 2026-07-24).
    deepseek_api_key: Optional[str] = None
    deepseek_model: str = "deepseek-v4-flash"
    deepseek_base_url: str = "https://api.deepseek.com"

    # Gemini: called via Google's OpenAI-compatible endpoint (no separate
    # google-generativeai dependency needed -- reuses the same openai
    # client as deepseek/groq above). Get a key at https://aistudio.google.com/apikey.
    gemini_api_key: Optional[str] = None
    gemini_model: str = "gemini-3.5-flash"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"

    max_llm_retries: int = 3
    llm_max_tokens: int = 15000

    # --- Search / SERP research ----------------------------------------
    # "serper" is implemented (research/serper_adapter.py). Leave unset to
    # run in degraded mode. See research/base.py and research/factory.py.
    search_api_key: Optional[str] = None
    search_provider: Optional[str] = None  # e.g. "serper", "tavily", "serpapi"

    # --- Flight schedule data (Aviationstack) ---------------------------
    # Free plan: 100 requests/month, no /v1/routes access (Basic+ only) --
    # see flight_data/aviationstack_adapter.py, which deliberately uses
    # /v1/flights?dep_iata=..&arr_iata=.. instead. Leave unset to run in
    # degraded mode (writer/fact-check fall back to normal hedge behavior
    # for route/schedule claims). No pricing is ever sourced from this --
    # price claims continue to go through the existing hedge/placeholder
    # rules regardless of this key.
    aviationstack_api_key: Optional[str] = None
    flight_data_cache_dir: str = "flight_cache"
    # Route schedules don't meaningfully change day to day -- a cached
    # result is reused for this many days before being re-fetched, to stay
    # well within the free-tier monthly quota. See flight_data/cache.py.
    flight_cache_ttl_days: int = 30

    # --- Auth (dashboard login) -----------------------------------------
    # Required once login is enabled -- signs the session-cookie JWT.
    # Generate one with:
    #   python -c "import secrets; print(secrets.token_hex(32))"
    # and put it in .env. Never commit a real value or reuse it across
    # environments (dev vs staging).
    secret_key: Optional[str] = None
    # Dashboard users, as a single JSON object string, e.g.:
    #   AUTH_USERS_JSON={"ashmit":{"password_hash":"$2b$12$...","role":"admin"}}
    # Replaces the old auth_users.json file. A real file wouldn't survive
    # on Vercel anyway (its filesystem is read-only/ephemeral at runtime),
    # so the user list has to live in an env var instead. Manage it with
    # `python manage_users.py add/remove/list` -- see that file's docstring.
    auth_users_json: Optional[str] = None

    session_max_age_minutes: int = 480  # 8 hours
    # False only for local http:// testing. Must be True on the staging
    # link (or any real deployment) -- a `Secure` cookie is refused by the
    # browser over plain http, so leaving this True is what actually
    # protects the session cookie in transit once real users are on it.
    session_cookie_secure: bool = True

    # --- Local storage --------------------------------------------------
    runs_dir: str = "runs"

    # --- SEO audit service (separate FastAPI app, own repo) -------------
    # Base URL of the "AI SEO Audit & Competitor Intelligence" platform's
    # server (its app/web/main.py). Run it on a different port than this
    # dashboard -- both default to 8000, so start the SEO service with
    # e.g. `uvicorn app.web.main:app --port 8001` and set this to match.
    # The dashboard backend proxies to POST/GET {seo_audit_service_url}/audits/...
    seo_audit_service_url: str = "http://localhost:8001"

    # --- Own site (for real internal-link URL discovery) ----------------
    # Base URL of the actual site this content is published to. Used by
    # InternalLinkingSchemaStage to fetch the CURRENT real sitemap before
    # suggesting internal links, so link targets are never stale/invented.
    site_base_url: str = "https://tiquetesdevuelos.com"


@lru_cache
def get_settings() -> Settings:
    return Settings()