# Skill: Groq API Integration

How we call the Groq LLM API for AI features in BereketAI v2.
Supersedes `claude-api-integration.md`, which is now deleted (it described Anthropic,
not Groq, and contained misleading prompt-caching instructions).

## The shared client

All Groq calls go through `app/ai/client.py`. Do NOT construct `AsyncGroq` elsewhere.

```python
# app/ai/client.py
from groq import AsyncGroq
from app.config import get_settings

_client: AsyncGroq | None = None

def get_groq_client() -> AsyncGroq:
    global _client
    if _client is None:
        settings = get_settings()
        _client = AsyncGroq(api_key=settings.groq_api_key, timeout=30.0)
    return _client
```

The singleton is lazily constructed so tests can import the module without
a live `GROQ_API_KEY` — the client is only instantiated when a call path is
actually exercised.

## Model selection

**Only one model in v1:** `llama-3.3-70b-versatile` — identical to BereketAI v1.
Read from settings: `settings.groq_model` (default `"llama-3.3-70b-versatile"`).
Do NOT hard-code the model string at the call site.

If a future phase introduces a second model tier (e.g. a smaller/faster model for
classification tasks), update `config.py` with a new settings field and document
the choice in an ADR.

## Prompt caching

**Groq has no documented prompt-cache mechanism** equivalent to Anthropic's
`cache_control: ephemeral`. There is no `cache_control` parameter to set.
Do not attempt to use it — it will either be silently ignored or cause an error.

Cost mitigation is layered defense instead:
1. `max_tokens=1024` per-request cap — hard ceiling on individual response cost.
2. `groq_daily_token_budget` daily counter (see `services/groq_budget.py`).
3. `slowapi` rate limit on user-facing endpoints (30/minute per IP for chat).
4. Small, stable system prompts — the business-context block is cached in-process
   (`services/business_context.py`) so the same DB state produces the same
   system prompt string on repeated requests within the same UTC day.

## Streaming calls (SSE endpoints)

```python
stream = await client.chat.completions.create(
    model=settings.groq_model,
    messages=groq_messages,
    max_tokens=DEFAULT_MAX_TOKENS,
    temperature=DEFAULT_TEMPERATURE,
    stream=True,
)

async for chunk in stream:
    delta = chunk.choices[0].delta.content  # may be None on the final chunk
    if delta is not None:
        yield _sse({"delta": delta})

    # Usage is delivered on the final chunk via chunk.x_groq.usage
    if chunk.x_groq is not None and chunk.x_groq.usage is not None:
        prompt_tokens = chunk.x_groq.usage.prompt_tokens or 0
        completion_tokens = chunk.x_groq.usage.completion_tokens or 0
```

Key points:
- `chunk.choices[0].delta.content` can be `None` — guard against it.
- Usage (prompt_tokens, completion_tokens) comes from `chunk.x_groq.usage` on the
  **last** chunk, not from every chunk. Accumulate from the final chunk only.
- The `usage` field on `ChatCompletionChunk` itself may also be populated depending
  on SDK version; prefer `chunk.x_groq.usage` as it is consistently present in
  streaming mode per the Groq Python SDK (>=0.13.0).

## Non-streaming calls (one-shot prompts)

```python
response = await client.chat.completions.create(
    model=settings.groq_model,
    messages=[{"role": "user", "content": prompt}],
    max_tokens=512,
    temperature=0.3,
    stream=False,
)
text = response.choices[0].message.content
prompt_tokens = response.usage.prompt_tokens
completion_tokens = response.usage.completion_tokens
```

Always call `await record_usage(prompt_tokens, completion_tokens)` after any
non-streaming call so the daily budget counter stays accurate.

## Budget discipline (mandatory)

**Before every Groq call:**
```python
from app.services.groq_budget import ensure_budget, record_usage, BudgetExceededError
await ensure_budget()   # raises BudgetExceededError if over cap → 503
```

**After every Groq call completes:**
```python
await record_usage(prompt_tokens, completion_tokens)
```

For streaming calls, `record_usage` is called after the generator finishes
(inside the `async for` loop's epilogue, after the done frame is yielded).

## `max_tokens` discipline

Always set `max_tokens` explicitly. Never leave it at the SDK default.
- Chat endpoint (streaming, user-facing): `max_tokens=1024`
- One-shot summary calls: `max_tokens=512` unless the prompt template specifies otherwise
- Template metadata should specify `DEFAULT_MAX_TOKENS` — the call site reads it from there.

## Error handling

| Error class | Action |
|---|---|
| `BudgetExceededError` | Return 503 with Turkish detail string before the Groq call. |
| Any exception mid-stream (after 200 sent) | Emit `{"error": "Yanıt yarıda kesildi. Tekrar deneyin."}` SSE frame and stop. |
| Any exception before stream starts | Return 503 `{"detail": "Asistan şu an cevap veremiyor. Birazdan tekrar deneyin."}`. |
| `groq.RateLimitError` (429 from Groq) | Treat as upstream error → 503 with Turkish detail. Do NOT surface Groq's English message. |

Do NOT use bare `except`. Catch specific exceptions where possible; use
`except Exception as exc` only in the streaming generator where any failure
mid-stream must emit an error frame rather than crash the connection.

## Retry policy

**No automatic retries in v1.** Groq's free tier has low rate limits; retrying
automatically could exhaust the daily budget faster and make outages harder to
diagnose. The 503 + Turkish toast is the explicit failure mode for the demo.

If a future phase moves to a paid Groq tier, add `tenacity` retries on
`groq.RateLimitError` and `groq.APIStatusError` (5xx) with exponential backoff
and a max of 3 attempts. Document in an ADR.

## Prompt templates

Templates live under `app/ai/prompts/<feature>.py`. Each exports:

```python
TEMPLATE_ID = "feature-name"
TEMPLATE_VERSION = "YYYY-MM-DD"
DEFAULT_MAX_TOKENS: int = 1024
DEFAULT_TEMPERATURE: float = 0.5

SYSTEM_PROMPT_PREFIX: str = "..."   # Turkish persona block
SAFETY_GUARDRAILS: str = "..."      # Turkish guardrails (v2 addition)

def build_system_prompt(context: str) -> str: ...
```

Call sites import `DEFAULT_MAX_TOKENS`, `DEFAULT_TEMPERATURE`, and
`build_system_prompt` — they do NOT hard-code model parameters.

## Logging conventions

Log at call boundaries with `structlog`. Never log message content (defensive —
keeps the door open for real-user data later). Always log token counts and latency.

```python
log.info(
    "chat.request",
    messages_count=N,
    prompt_tokens=pt,
    completion_tokens=ct,
    latency_ms=ms,
    outcome="ok",  # or "rate_limited" / "budget_exceeded" / "upstream_error"
)
```

`system_prompt_chars=len(system_content)` is acceptable for diagnostic logging;
the full system prompt text is NOT logged.

## What we do NOT use in v1

- Tool / function calling — defer to a future phase. Plain text only.
- JSON mode / structured output — use string-level extraction if needed.
- Batch API — not available on Groq; irrelevant for v1.
- Prompt caching — not available on Groq (see above).
- Image / audio / multimodal inputs — text-in, text-out only.
