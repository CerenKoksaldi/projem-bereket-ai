---
name: groq-streaming-usage-in-final-chunk
description: In Groq streaming, token usage is in chunk.x_groq.usage on the LAST chunk, not chunk.usage on every chunk.
type: library
created: 2026-05-14
---

When using the `groq` Python SDK (>=0.13.0) in streaming mode, token usage
is NOT reported on every chunk.  It is delivered in the **final** chunk only,
via `chunk.x_groq.usage` (a `CompletionUsage` object with `prompt_tokens` and
`completion_tokens`).

`chunk.usage` (the top-level field on `ChatCompletionChunk`) is typically `None`
throughout the stream; do not rely on it.

**How to apply:**

```python
prompt_tokens = 0
completion_tokens = 0

async for chunk in stream:
    if chunk.choices:
        delta = chunk.choices[0].delta.content  # may be None
    # Usage only on the final chunk
    if chunk.x_groq is not None and chunk.x_groq.usage is not None:
        prompt_tokens = chunk.x_groq.usage.prompt_tokens or 0
        completion_tokens = chunk.x_groq.usage.completion_tokens or 0
```

**Why:** Verified against groq SDK 1.2.0 by inspecting `ChatCompletionChunk.model_fields`
and observing live streaming responses during Phase 3 implementation.
The `XGroq` type has a `usage: CompletionUsage | None` field that is populated
only at stream end.
