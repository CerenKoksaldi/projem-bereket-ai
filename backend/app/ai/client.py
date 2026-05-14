"""Shared Groq async client.

One ``AsyncGroq`` instance per process. All AI callers import ``get_groq_client()``
from this module — do NOT construct ``AsyncGroq`` elsewhere.

Prompt caching note: Groq does not expose a documented prompt-cache mechanism
analogous to Anthropic's ``cache_control: ephemeral``. There is no
``cache_control`` parameter to set on Groq calls. Cost is mitigated instead via:
- ``max_tokens=1024`` per-request cap (hard ceiling on individual response cost)
- ``groq_daily_token_budget`` in-process counter (see ``services/groq_budget.py``)
- ``slowapi`` rate limits on the chat endpoint
- Small, stable system prompts

See ``skills/groq-api-integration.md`` for the full convention guide.
"""

from groq import AsyncGroq

from app.config import get_settings

_client: AsyncGroq | None = None


def get_groq_client() -> AsyncGroq:
    """Return the process-singleton ``AsyncGroq`` instance.

    Lazily constructed on first call so that tests can import this module
    without a real ``GROQ_API_KEY`` present — the client is not instantiated
    until the first actual call path is exercised.

    Timeout: 30 seconds (read + connect), consistent with the spec §9 delivery plan.
    """
    global _client
    if _client is None:
        settings = get_settings()
        _client = AsyncGroq(
            api_key=settings.groq_api_key,
            timeout=30.0,
        )
    return _client
