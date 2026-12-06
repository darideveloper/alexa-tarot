"""OpenRouter client: one completion call with timeout, cap and retries.

The reading engine and the chat command only know `complete`; the HTTP shape
stays here (docs/plan-arquitectura.md §5).
"""

import time

import requests
from django.conf import settings

URL = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT = 30
MAX_OUTPUT_TOKENS = 1200
ATTEMPTS = 3
BACKOFF = 1.0


class LlmError(Exception):
    """The model call failed after every attempt."""


def complete(messages, *, reasoning=False, max_tokens=None, model=None):
    """Return the assistant text for `messages`, retrying transient failures."""
    api_key = settings.OPENROUTER_API_KEY
    if not api_key:
        raise LlmError("OPENROUTER_API_KEY is not set")

    payload = {
        "model": model or settings.LLM_MODEL,
        "messages": messages,
        "max_tokens": min(max_tokens or MAX_OUTPUT_TOKENS, MAX_OUTPUT_TOKENS),
        "reasoning": {"enabled": bool(reasoning)},
    }
    headers = {"Authorization": f"Bearer {api_key}"}
    last = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            response = requests.post(URL, json=payload, headers=headers, timeout=TIMEOUT)
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
            if not isinstance(text, str) or not text.strip():
                raise ValueError("empty completion content")
            return text
        except (
            requests.RequestException,
            KeyError,
            IndexError,
            TypeError,
            ValueError,
        ) as exc:
            last = exc
            if attempt < ATTEMPTS:
                time.sleep(BACKOFF * attempt)
    raise LlmError(f"OpenRouter failed after {ATTEMPTS} attempts: {last}") from last
