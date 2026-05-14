---
name: slowapi-budget-sse-pattern
description: When budget is exceeded before an SSE stream starts, return StreamingResponse not JSONResponse to keep Content-Type consistent.
type: anti-pattern
created: 2026-05-14
---

When a streaming endpoint checks a budget (or any pre-flight guard) and the
check fails before the first SSE frame is sent, it is tempting to return a
plain `JSONResponse(status_code=503, ...)`.

**Why that breaks things:** The frontend opens an `EventSource` (or uses
`fetch` with a `ReadableStream`) expecting `text/event-stream`. A `JSONResponse`
comes back with `application/json` and a non-200 status code. Browser
`EventSource` treats any non-200 as a network error and retries indefinitely.
Custom `fetch`-based SSE readers also see an unexpected Content-Type and cannot
parse the body as SSE frames.

**How to apply:** Always return a `StreamingResponse` that wraps a one-shot
async generator emitting a single `data: {"error": "..."}` frame and then
closes, regardless of where the failure occurs.

```python
async def _budget_error() -> AsyncGenerator[str, None]:
    yield _sse({"error": "Günlük AI kullanım limiti aşıldı."})

return StreamingResponse(
    _budget_error(),
    media_type="text/event-stream",
    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
)
```

This keeps the wire format uniform: the frontend's SSE reader always gets an
`error` frame it can handle, and the connection closes cleanly after one frame.
