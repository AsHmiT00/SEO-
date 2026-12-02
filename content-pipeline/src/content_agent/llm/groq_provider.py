"""Groq: OpenAI-API-compatible, free no-credit-card tier.

Useful for testing the whole pipeline end-to-end before an Anthropic or
OpenAI key is available. Rate limits are modest (tens of requests/minute,
low thousands of tokens/minute on the free tier), which is exactly the
`retry` + `wait_exponential` in the base retryable-error path is for.

Model names on Groq's free catalog change fairly often -- if `groq_model`
in `.env` returns a 404, check the current list at
https://console.groq.com/docs/models and update `GROQ_MODEL`.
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


class GroqProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.groq.com/openai/v1",
        max_tokens: int = 4096,
        max_retries: int = 3,
    ):
        super().__init__(max_retries=max_retries)
        if OpenAI is None:
            raise ImportError(
                "The 'openai' package is required for GroqProvider (Groq's API "
                "is OpenAI-compatible). Install it with: uv pip install openai"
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
