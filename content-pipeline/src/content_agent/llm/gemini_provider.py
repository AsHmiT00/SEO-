"""Gemini via Google's OpenAI-compatible endpoint
(`https://generativelanguage.googleapis.com/v1beta/openai/`) -- this lets us
reuse the same `openai` SDK client as DeepSeek/Groq instead of pulling in a
separate `google-generativeai` dependency. Same reasoning as the other
OpenAI-compatible providers in this package: one client, one code path,
provider differences are just api_key/base_url/model.

Model choice: default is `gemini-3.5-flash` -- the current GA/stable Flash
model as of mid-2026 (also what the `gemini-flash-latest` alias resolves
to). `gemini-2.5-flash` has been cut off for new API users -- do not
default to it. Override with `GEMINI_MODEL` in `.env` for a different tier
(e.g. `gemini-3.1-pro` for heavier reasoning, `gemini-3.1-flash-lite` for
cheaper/high-volume) -- no code change needed. Google's model lineup moves
fast; if you hit a 404 "model no longer available" error again, check
https://ai.google.dev/gemini-api/docs/changelog for the current model list.
"""

from __future__ import annotations

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from content_agent.llm.base import LLMProvider

try:
    from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

    _RETRYABLE_ERRORS: tuple = (RateLimitError, APIConnectionError, APIStatusError)
except ImportError:  # pragma: no cover - exercised only when dependency missing
    OpenAI = None  # type: ignore[assignment]
    _RETRYABLE_ERRORS = (Exception,)


class GeminiProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/",
        max_tokens: int = 4096,
        max_retries: int = 3,
    ):
        super().__init__(max_retries=max_retries)
        if OpenAI is None:
            raise ImportError(
                "The 'openai' package is required for GeminiProvider (used here "
                "against Gemini's OpenAI-compatible endpoint). Install it with: "
                "uv pip install openai"
            )
        self._client = OpenAI(api_key=api_key, base_url=base_url)
        self._model = model
        self._max_tokens = max_tokens

    @retry(
        reraise=True,
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1, min=1, max=20),
        retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    )
    def _complete(self, system: str, user: str) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            max_tokens=self._max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return response.choices[0].message.content or ""