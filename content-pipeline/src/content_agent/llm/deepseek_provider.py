"""DeepSeek: OpenAI-API-compatible, priced far below Anthropic/OpenAI/Groq's
paid tiers -- a reasonable default even once a "real" key exists, not just a
stopgap like Groq.

Model choice: `deepseek-v4-flash` (non-thinking mode) rather than the legacy
`deepseek-chat`/`deepseek-reasoner` aliases, which DeepSeek has scheduled for
deprecation (2026-07-24) -- new integrations should use the explicit model
IDs. Flash's non-thinking mode is the right default for this pipeline: every
stage asks for a single structured JSON object, and a chain-of-thought
preamble (thinking mode / `deepseek-v4-pro`) mostly adds latency and cost
here rather than better JSON. If a future stage needs harder reasoning,
override `DEEPSEEK_MODEL=deepseek-v4-pro` in `.env` -- no code change needed.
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


class DeepSeekProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.deepseek.com",
        max_tokens: int = 4096,
        max_retries: int = 3,
    ):
        super().__init__(max_retries=max_retries)
        if OpenAI is None:
            raise ImportError(
                "The 'openai' package is required for DeepSeekProvider (DeepSeek's "
                "API is OpenAI-compatible). Install it with: uv pip install openai"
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
