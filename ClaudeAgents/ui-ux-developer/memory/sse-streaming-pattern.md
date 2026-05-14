---
name: sse-streaming-pattern
description: Pattern for consuming SSE over POST fetch + ReadableStream in Next.js client components
type: api-quirk
created: 2026-05-14
---

The Strateji Odasi chat endpoint uses `POST /api/v1/chat` with a `text/event-stream` response.
`EventSource` cannot POST, so we use `fetch` + `ReadableStream`:

```ts
const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
```

SSE frames arrive as `data: <json>\n\n`. Because chunk boundaries can split a frame
mid-JSON, **buffer until the double-newline**, then split and parse. The pattern:

```ts
buffer += chunk;
const frames = buffer.split("\n\n");
buffer = frames.pop() ?? ""; // keep the incomplete tail
```

**Why:** Without buffering, a partial `data: {"delta": "he` chunk would throw a JSON.parse
error and silently drop the token. The buffer collapses partial reads before parsing.

**How to apply:** Any future streaming endpoint follows the same async-generator pattern
in `lib/api/client.ts`. Phase 5 confirmed this works for GET SSE endpoints too
(`competitorStrategyStream`). The hook consuming it uses
`for await (const frame of api.competitors.strategyStream(...))`.

**Query key for quick-questions:** `["chat", "quickQuestions"]` with `staleTime: Infinity`
(the list never changes without a server restart).

**recharts custom Tooltip:** Do NOT use `TooltipProps<number, string>` and then cast `payload[0]`
— TS errors because the generic `payload` type doesn't include the entry shape. Instead, define
a narrow `interface CustomTooltipProps { active?: boolean; payload?: Array<{ payload: ChartEntry }> }`
and pass that directly to the component. The `content={<CustomTooltip />}` prop on `<Tooltip>`
accepts `ReactElement` so this works without adapter types.
