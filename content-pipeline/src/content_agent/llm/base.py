"""Provider-agnostic LLM interface.

Design choice: rather than relying on each provider's own function-calling /
tool-use API for structured output (Anthropic and OpenAI shapes differ enough
that abstracting them well is more code than it saves), every provider just
implements `_complete(system, user) -> str`. This base class handles asking
for JSON, validating it against a Pydantic model, and retrying with the
validation error fed back to the model if it gets the shape wrong. This is
simple, provider-agnostic, and easy to test with a fake provider.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Type, TypeVar

from loguru import logger
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)

# Matches a backslash NOT followed by a character that's valid after a
# backslash in JSON (" \ / b f n r t u). Some providers (Gemini has been
# observed doing this; DeepSeek/Anthropic/OpenAI generally don't) emit
# "almost JSON" with stray backslashes -- e.g. an escaped apostrophe \' ,
# which isn't a valid JSON escape (unlike Python/JS strings, JSON has no \').
# These make json.loads fail with "Invalid \escape" even though the rest of
# the object is well-formed and the model's *intent* was just a literal
# backslash or apostrophe.
_INVALID_ESCAPE_RE = re.compile(r'\\(?!["\\/bfnrtu])')


def _repair_invalid_escapes(text: str) -> str:
    """Best-effort fix for stray backslashes that aren't valid JSON escapes.
    Doubles them up (turning e.g. \\' into \\\\' , a literal backslash
    followed by an apostrophe) rather than dropping them, so no character
    the model intended to include is silently lost."""
    return _INVALID_ESCAPE_RE.sub(r"\\\\", text)


def _extract_json(raw: str) -> str:
    """Pull a JSON object out of a raw LLM response, tolerating code fences
    or stray commentary before/after the JSON."""
    fenced = _JSON_FENCE_RE.search(raw)
    if fenced:
        return fenced.group(1).strip()

    stripped = raw.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        return stripped

    # Fall back to the first {...} span in the text.
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and end > start:
        return stripped[start : end + 1]

    return stripped


class LLMProvider(ABC):
    def __init__(self, max_retries: int = 3):
        self.max_retries = max_retries

    @abstractmethod
    def _complete(self, system: str, user: str) -> str:
        """Return the raw text completion for a single system+user turn."""

    def generate_structured(self, system: str, user: str, response_model: Type[T]) -> T:
        schema_hint = (
            f"\n\nRespond with ONLY a single valid JSON object matching this schema "
            f"(no prose, no markdown fences, no explanation):\n"
            f"{json.dumps(response_model.model_json_schema(), indent=2)}"
        )
        current_user = user + schema_hint
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            raw = self._complete(system, current_user)
            json_text = _extract_json(raw)
            try:
                return response_model.model_validate_json(json_text)
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                # Before burning a full retry round-trip to the LLM, try a
                # cheap local repair for the specific "invalid \escape"
                # failure mode -- costs nothing and fixes the common case
                # (a stray backslash/apostrophe) without changing any of
                # the model's actual content.
                if isinstance(exc, json.JSONDecodeError) or (
                    isinstance(exc, ValidationError) and "json_invalid" in str(exc)
                ):
                    repaired = _repair_invalid_escapes(json_text)
                    if repaired != json_text:
                        try:
                            return response_model.model_validate_json(repaired)
                        except (ValidationError, ValueError, json.JSONDecodeError):
                            pass  # repair didn't help -- fall through to normal retry

                last_error = exc
                logger.warning(
                    "LLM structured output failed validation (attempt {}/{}): {}",
                    attempt,
                    self.max_retries,
                    exc,
                )
                current_user = (
                    f"{user}\n\nYour previous response was invalid. Error:\n{exc}\n"
                    f"Respond again with ONLY a valid JSON object matching this schema:\n"
                    f"{json.dumps(response_model.model_json_schema(), indent=2)}"
                )

        raise RuntimeError(
            f"LLM failed to produce output matching {response_model.__name__} "
            f"after {self.max_retries} attempts. Last error: {last_error}"
        )