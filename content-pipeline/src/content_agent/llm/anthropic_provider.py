from __future__ import annotations

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from content_agent.llm.base import LLMProvider

try:
    # Imported at module load, but only raises if this provider is actually
    # instantiated -- callers who only use OpenAI never need `anthropic` installed.
    from anthropic import Anthropic, APIConnectionError, APIStatusError, RateLimitError

    _RETRYABLE_ERRORS: tuple = (RateLimitError, APIConnectionError, APIStatusError)
except ImportError:  # pragma: no cover - exercised only when dependency missing
    Anthropic = None  # type: ignore[assignment]
    _RETRYABLE_ERRORS = (Exception,)


class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, max_tokens: int = 4096, max_retries: int = 3):
        super().__init__(max_retries=max_retries)
        if Anthropic is None:
            raise ImportError(
                "The 'anthropic' package is required for AnthropicProvider. "
                "Install it with: uv pip install anthropic"
            )
        self._client = Anthropic(api_key=api_key)
        self._model = model
        self._max_tokens = max_tokens

    @retry(
        reraise=True,
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1, min=1, max=20),
        retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    )
    def _complete(self, system: str, user: str) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=self._max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(block.text for block in response.content if block.type == "text")
