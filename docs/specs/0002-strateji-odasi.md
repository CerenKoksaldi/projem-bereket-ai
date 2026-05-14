# Spec: 0002 — Strateji Odası (Streaming Chat with Sanal CEO)

- **Status:** DRAFT — awaiting user approval
- **Owner:** system-architect
- **Date:** 2026-05-14
- **Implementors:** `backend-developer` (steps 1–4), `ui-ux-developer` (steps 5–6)
- **Supersedes:** none
- **Builds on:** `docs/specs/0001-data-model.md` (entities, endpoints, money-as-cents, time-as-UTC, demo-date-rebase).

## Goal

Ship the single most demo-defining feature of BereketAI v2: a Turkish-language streaming chat at `/uygulama/strateji` where the user converses with a "Sanal CEO" that grounds every answer in the seeded business data (top products, last-7-days orders, reviews, returns). Backend exposes one new endpoint, `POST /api/v1/chat`, that streams tokens via Server-Sent Events from Groq's `llama-3.3-70b-versatile`. Frontend renders an accessible chat surface that streams tokens into the trailing assistant message in real time. Session-only state; refresh clears the conversation.

## Non-goals

- **No conversation persistence.** No `conversations` table, no DB writes for chat traffic. Conversation lives in the browser's React state only. (See §10 OQ-1.)
- **No tool / function calling.** Plain text only. The v1 `strateji_karar_kartlari_ai` "decision cards" feature is not in scope for v1 of Strateji Odası and may return in Phase 6+ as a sibling endpoint, not as Groq tool-calls. (See §10 OQ-2.)
- **No multi-user / per-user history.** One demo user. No `user_id` on chat requests.
- **No retrieval-augmented generation (RAG) over arbitrary CSVs or documents.** The business context block is a deterministic, hand-shaped Turkish summary of the existing DB — no vector store, no embeddings.
- **No prompt caching.** Groq does not expose a documented prompt-cache mechanism analogous to Anthropic's `cache_control: ephemeral`. We make the system prompt small and accept the per-request prompt cost. (See §10 Risk: cost.)
- **No real-time business-data refresh from outside `/demo/reset`.** The context block is derived from the same DB the Phase 2 seeder populated. The only mutation path in v1 is `POST /api/v1/demo/reset`; that's also the only cache-invalidation trigger.
- **No file upload, no image input, no voice.** Text-in, text-out.
- **No abort / cancel of an in-flight stream from the client.** The user can ignore the stream or close the tab; we don't expose a server-side cancel token in v1. (Practically: Groq responses are short and the `max_tokens` cap bounds duration.)
- **No `GET /api/v1/chat/health` or similar.** The existing `/healthz` already proves Groq reachability per Phase 1.

## Modules affected

| Module | Change | Summary |
|---|---|---|
| `backend/app/ai/client.py` | **new** | Process-singleton `AsyncGroq` client. Reads `groq_api_key` from settings. Exposes `get_groq_client()` returning a cached instance. Centralizes timeouts/retries so the prompt code doesn't repeat them. |
| `backend/app/ai/prompts/__init__.py` | **new** | Empty marker; makes `prompts` a package. |
| `backend/app/ai/prompts/strateji_sohbet.py` | **new** | System-prompt template + a `build_system_prompt(business_context: str) -> str` function. Holds the verbatim Turkish persona + safety guardrails text. Does not call the LLM. |
| `backend/app/services/business_context.py` | **new** | Async `get_business_context(session) -> BusinessContext` that pulls the snapshot data from PG/SQLite via SQLAlchemy services and renders it as a stable Turkish text block. Internally caches on a content-hash key (see §6). |
| `backend/app/services/groq_budget.py` | **new** | Process-singleton daily token spend tracker. Reads `groq_daily_token_budget` (already in `config.py`). Exposes `assert_within_budget()` (raises `BudgetExceeded`) and `record_usage(prompt_tokens, completion_tokens)`. UTC-day rollover. In-memory only — resets on restart (acceptable for demo). |
| `backend/app/api/v1/chat.py` | **new** | `POST /api/v1/chat` — SSE-streaming endpoint. Applies rate limit via `slowapi`. Validates request body. Builds system prompt. Streams Groq tokens to client. Records usage on `done`. Translates Groq exceptions to 503 with Turkish detail. |
| `backend/app/main.py` | **modified** | Mount the new `chat` router under `/api/v1`. No other change. |
| `backend/app/services/dashboard.py` *(existing from Phase 2 — file may be `app/api/v1/dashboard.py`; rename if it materially helps)* | **modified (light)** | Expose a tiny helper `get_latest_ids(session) -> tuple[int|None, int|None, int|None, int]` returning `(max_order_id, max_review_id, max_return_id, products_count)` used by the business-context cache key. If the implementor prefers, this helper can live directly inside `business_context.py` — either is fine. |
| `frontend/src/lib/api/chat.ts` | **new** | Typed `streamChat(messages: ChatMessage[]): AsyncIterable<ChatStreamEvent>` helper using `fetch` + `ReadableStream`. Parses SSE frames. |
| `frontend/src/hooks/use-streaming-chat.ts` | **new** | Stateful hook: holds the message list, exposes `submit(text)`, drives the streaming reader, surfaces `isStreaming`/`error`. |
| `frontend/src/components/features/chat/message-list.tsx` | **new** | Renders the scrollable conversation. Auto-scrolls to bottom when a new token arrives. |
| `frontend/src/components/features/chat/message.tsx` | **new** | One message bubble — variants for `user` / `assistant`. Renders Turkish-readable line breaks; **no Markdown / no HTML rendering** in v1 (plain text only). |
| `frontend/src/components/features/chat/chat-input.tsx` | **new** | Textarea + send button. Disabled while streaming or while rate-limited. Enter sends, Shift+Enter inserts newline. |
| `frontend/src/app/uygulama/strateji/page.tsx` | **modified** | Replace Phase-2 placeholder with the assembled chat surface: optional "hızlı sorular" prompt-chip row above the message list, message list, chat input. Includes a "Sohbeti temizle" button that resets the in-memory state. |

## Cross-cutting constraints (apply throughout)

1. **Stack pivot from plan: Groq, not Anthropic.** The plan originally chose Claude. The user has only a Groq key and BereketAI v1 was already on Groq. **Model:** `llama-3.3-70b-versatile` (identical to v1, so prompt-portability risk is closed). **SDK:** `groq` Python package (OpenAI-compatible interface). This deviation is binding for v1; if the user later switches to Anthropic, a superseding spec + ADR will be filed at that time.
2. **No prompt caching.** Groq does not expose a documented mechanism equivalent to Anthropic's `cache_control: ephemeral`. The plan's instruction to "put the big business-context block in system with `cache_control: ephemeral`" is **not applicable** to Groq and is removed. Cost mitigation is layered defense instead (see §6 cache + §4 token budget + §4 max_tokens cap).
3. **Money-as-cents.** Per the system-architect memory `money-as-cents`. The business-context block renders money as TL **with two decimals**, computed `cents / 100`, never from a `Float` column. Example: `25986 → "259,86 TL"` (Turkish decimal comma; render in the service, not the LLM).
4. **Time-as-UTC.** Per memory `time-as-utc`. Aggregations like "last 7 days" use a fixed reference clock `now_utc = datetime.now(UTC)` computed once at the start of context-block assembly. Boundaries: `(now_utc - timedelta(days=7), now_utc]`, closed-right. Same `now_utc` reused for every sub-query so cross-aggregate consistency is preserved.
5. **Turkish statuses as strings.** Per memory `turkish-statuses-as-strings`. The context block aggregates over the raw Turkish literals (`teslim edildi`, `pozitif`, …). No translation, no enum mapping.
6. **Portable types.** Per memory `portable-types-sqlite-postgres`. No new tables in this spec; no portability concern beyond using parameterized SQLAlchemy queries (no PG-specific aggregates like `STRING_AGG` — use `func.count`, `func.sum`, `func.avg`, plain `group_by`).
7. **Demo-date-rebase.** Per memory `demo-date-rebase-pattern`. All "last 7 days" math is against the rebased `order_date` / `review.date` / `return_date` already shifted by the seeder. Nothing in this spec re-rebases or knows the rebase delta; it just queries `WHERE order_date >= now_utc - 7d` and the rebase makes the result populous.
8. **Logging.** All chat traffic is logged via `structlog` with fields `event="chat.request"`, `messages_count`, `prompt_tokens`, `completion_tokens`, `latency_ms`, `outcome` (`"ok"` / `"rate_limited"` / `"budget_exceeded"` / `"upstream_error"`). **No message content in logs** (defensive — keeps the door open for real-user data later). User IP is logged because `slowapi` keys on it; that's acceptable demo-grade.
9. **No file in `backend/app/ai/` calls SQLAlchemy directly.** The `prompts/` module is text-only. The LLM call site (`api/v1/chat.py`) composes `prompts/strateji_sohbet.build_system_prompt(...)` with the output of `services/business_context.get_business_context(...)`. This separation is the same boundary the rest of the project uses between services and presentation.

## Chat contract

### 4.1 Endpoint shape

`POST /api/v1/chat`

**Request body (JSON):**

```jsonc
{
  "messages": [
    {"role": "user", "content": "Bu hafta en çok satan ürün nedir?"},
    {"role": "assistant", "content": "Bu hafta MUM-007 öne çıkıyor..."},
    {"role": "user", "content": "Stok yetiyor mu peki?"}
  ]
}
```

- `messages: list[ChatMessage]`, `min_length=1`, `max_length=40` (= 20 user/assistant turns).
- `ChatMessage.role: Literal["user", "assistant"]`. Pydantic rejects `"system"` — the system prompt is constructed server-side and never accepted from the client.
- `ChatMessage.content: str`, `min_length=1`, `max_length=4000`.
- The **last** message must be `role="user"`. If not, return 400.
- No `conversation_id`. State is client-held. See §10 OQ-1.

**Response:**

- `Content-Type: text/event-stream; charset=utf-8`.
- `Cache-Control: no-cache, no-transform`.
- `X-Accel-Buffering: no` (defensive — disables proxy buffering on Railway/NGINX-like ingress).
- Body: a sequence of SSE frames terminated by a single `done` frame. See §7 for the wire format.

**Status codes:**

| Code | Cause | Body |
|---|---|---|
| 200 | Streaming starts. (SSE; tokens follow.) | event stream |
| 400 | Malformed body, empty `messages`, role-order violation, content > 4000 chars. | `{"detail": "Mesaj formatı geçersiz."}` (or a more specific Turkish string per Pydantic validation; map common cases) |
| 429 | `slowapi` rate limit exceeded (30 req/min per IP). | `{"detail": "Strateji odası dakikada en fazla 30 mesaj yanıtlayabilir. Biraz bekleyip tekrar deneyin."}` |
| 503 | Upstream Groq error (network, 5xx, timeout) **or** daily token budget exhausted. | `{"detail": "Asistan şu an cevap veremiyor. Birazdan tekrar deneyin."}` (network/5xx) or `{"detail": "Günlük yapay zekâ kullanım limiti doldu. Yarın tekrar deneyin."}` (budget) |

When the **stream has already started** (200 emitted) and Groq fails mid-stream, the server emits a final SSE frame `data: {"error": "Yanıt yarıda kesildi. Tekrar deneyin."}` and closes the connection. The frontend treats this identically to a 503.

### 4.2 Conversation state model

**Decision: client-side.** Each request carries the full history (capped at 40 messages = 20 turns). Rationale:

- One demo user, no auth, no need for a per-session ID.
- Survives Vercel cold starts and serverless scaling (no shared in-memory store on the backend).
- Refresh-clears-conversation is an explicit Phase 3 exit criterion from the plan; client-side trivially satisfies it.
- Simpler debugging: the request body is the conversation.

**Tradeoff accepted:** request payload grows with conversation length. At 20 turns × ~500 chars avg ≈ 10 KB request, well under any practical limit. The 40-message cap protects against unbounded growth.

### 4.3 Rate limit

`slowapi`, keyed by client IP, default `30/minute`. Configured via a new env var `CHAT_RATE_LIMIT` (default `"30/minute"`), mirroring the existing `DEMO_RESET_RATE_LIMIT` pattern in `config.py`. On 429, `slowapi`'s standard error handler returns the Turkish detail string above. Same pattern already proven for `POST /api/v1/demo/reset`.

### 4.4 Token budget

Two layers of cost defense:

1. **Per-request cap.** `max_tokens=1024` on every Groq call. Hard ceiling on individual response cost.
2. **Daily aggregate cap.** `groq_daily_token_budget` (default `200_000`, already in `config.py`) is enforced by an in-process counter in `services/groq_budget.py`. Counter resets at UTC midnight. **Before** each Groq call, `assert_within_budget()` raises `BudgetExceeded` if the counter is already at/over the cap; `chat.py` translates this to a 503 with the budget detail string. **After** each call (on the terminal SSE frame), `record_usage(prompt_tokens, completion_tokens)` increments the counter.

The budget counter is per-process and in-memory: on Railway with a single backend instance this is fine; on a multi-instance deploy the budget is per-instance × instance count. Documented as Risk in §9.

### 4.5 Error responses

All `detail` strings are Turkish (the frontend surfaces them directly as toasts). Frontend never displays a raw English error from the SDK. The mapping table above is the complete contract.

## System prompt structure

The actual prompt text is **not embedded in this spec**; the `backend-developer` ports it verbatim from `C:\Users\ceren\BereketAI\llm_service.py:369` (`strateji_sohbet_motoru`) into `app/ai/prompts/strateji_sohbet.py`. Since the model is identical (`llama-3.3-70b-versatile` in both v1 and v2), no behavioral re-tuning is expected.

The system message is assembled, in order, by `build_system_prompt(business_context: str) -> str`:

1. **Persona block.** Verbatim port of v1's `Sen BereketAI'sın...` opener (the "Sanal CEO" persona): Turkish, no plaza jargon, data-driven, ground answers in numbers.
2. **Business context block.** The output of `services/business_context.get_business_context(...)` — see §6 for shape and contents.
3. **Safety / scope guardrails (NEW vs. v1; portfolio-defensive).** A short closing Turkish paragraph stating:
   - Yalnızca verilen iş verisiyle ilgili soruları yanıtla.
   - Yasal, tıbbi, finansal yatırım veya kişisel tavsiye **verme**; gerekirse "bu konuda profesyonel danışmanlık alın" diye yönlendir.
   - Veri görmediğin bir soru için "elimde bu konuda yeterli veri yok" de — uyduruk sayı verme.
   - Müşteri kişisel verilerini tekrar etme; analitik ifade yeterli ("X müşteri" değil, "müşterilerin %X'i").

The exact wording of the guardrails is the backend-developer's call within these bullets; preserve the v1 Turkish voice from item 1.

**Temperature:** `0.5`, matching the v1 setting at `llm_service.py:391`.

**Why guardrails are NEW:** v1 ran in a single-user Streamlit prototype with no public exposure. v2's portfolio demo is publicly URL-accessible — a stranger can paste anything. The guardrails are cheap defense and don't change the data-grounded answer for legitimate questions.

## Business context block

`services/business_context.get_business_context(session) -> BusinessContext` returns a pydantic model with two fields:

```python
class BusinessContext(BaseModel):
    text: str          # the Turkish bullet-block sent to the LLM
    cache_key: str     # the hash used for in-process caching (see below)
```

Only `text` enters the system prompt. `cache_key` is used internally by `chat.py` for logging / cache hit telemetry.

### 6.1 What goes in (in this exact order in the rendered block)

1. **Ürün portföyü özeti** — top 5 products ordered by `stock_quantity DESC, is_bestseller DESC, code ASC`. Each item: `{code}: {name} — fiyat {price_tl} TL, stok {n} adet{, ÇOK SATAN if is_bestseller}`. Plus a one-line summary `Toplam aktif ürün: {n_active}, kritik stok altı (15 adet): {n_low}`.
2. **Son 7 günün siparişleri** — count, total revenue (TL formatted), top-selling SKU by quantity. Query: `WHERE order_date >= now_utc - 7d`, aggregate `count(*)`, `sum(total_cents)`, and for the top SKU group by `order_items.product_id` then sum `quantity`, take #1. If zero orders in 7 days, render `Son 7 günde sipariş kaydı yok.`.
3. **Yorum özeti** — count, avg rating (1 decimal), sentiment distribution `pozitif/negatif/nötr` as percentages summing to 100. Aggregated over **all** reviews, not last-7-days (the seed has only 168 reviews and a 7-day window would often be empty).
4. **İade özeti** — count, top `reason_code` by frequency. Aggregated over all returns.
5. **Tarih bilgisi.** A single trailing line `Bağlam oluşturulma zamanı: {now_utc.isoformat()}` so the LLM knows the reference moment for "this week".

**Rendered as a Turkish bullet-style plain-text block, ≤ ~1500 tokens.** No JSON, no Markdown table syntax — bullets only (`- `), to keep tokenization compact and prevent the model from echoing formatting back. Backend-developer picks the exact strings; the data above is the contract.

**Deterministic output:** given the same DB state and the same calendar date (UTC), the same `text` is produced. Money formatting uses `f"{cents/100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")` (Turkish convention `1.234,56 TL`) or equivalent — keep it stable.

### 6.2 In-process cache

```
cache_key = sha256(f"{max_order_id}:{max_review_id}:{max_return_id}:{products_count}:{date_utc}").hexdigest()
```

- `max_order_id`, `max_review_id`, `max_return_id`: `SELECT max(id) FROM <table>` — three cheap index lookups. `None`s become the literal string `"none"`.
- `products_count`: `SELECT count(*) FROM products` — cheap on 30 rows.
- `date_utc`: `now_utc.date().isoformat()`. This makes the cache key advance once per UTC day so "Son 7 günün" stays accurate even if the DB hasn't changed; on day rollover the cache transparently misses and recomputes.

Implementation: a module-level dict `_cache: dict[str, BusinessContext] = {}` with a size cap of 8 entries (LRU eviction via `collections.OrderedDict` is fine — at scale of "8 keys" it's not worth importing `functools.lru_cache`).

**Eviction path on `/demo/reset`:** the seeder TRUNCATEs + reseeds, which resets autoincrement sequences (per Phase 2 §6.2). New row IDs after reset are `1, 2, 3, …` again; max(id) collapses; the cache key changes; the old entry is left in the dict (will be evicted by LRU pressure) and the new context is rebuilt on the next chat request. No explicit purge call needed — but for cleanliness, `business_context.py` exposes a `clear_cache()` function the `/demo/reset` handler may call. The handler **should** call it (defensive), but correctness does not depend on it.

**What cache does NOT cover:** if an operator manually edits the DB (outside of `/demo/reset`) and the max-IDs / count don't change, the cache will serve stale data. Acceptable for v1 — there is no path to manual edits in the demo. Documented as Risk in §9.

## SSE wire format

The endpoint returns `text/event-stream`. Each frame is a single line `data: <json>\n\n` (SSE standard double-newline frame terminator). The JSON has one of two shapes:

```text
data: {"delta": "Merhaba"}

data: {"delta": " patron!"}

data: {"delta": " Bu hafta MUM-007 öne çıkıyor."}

data: {"done": true, "usage": {"prompt_tokens": 1342, "completion_tokens": 87}}

```

- **Token frames** carry `{"delta": "<str>"}`. The frontend appends `delta` to the trailing assistant message. Empty/whitespace-only deltas are valid and must be preserved (whitespace can matter for word boundaries; the Groq SDK emits them).
- **Terminator frame** is exactly one: `{"done": true, "usage": {"prompt_tokens": int, "completion_tokens": int}}`. The frontend stops reading on `done: true`.
- **Mid-stream error frame** (rare): `{"error": "<turkish_string>"}` — sent if Groq raises after the stream started. The frontend treats this as a stream-end and surfaces a toast.

No `event: ` field, no `id: ` field, no retry hints — pure `data:` lines. Single content-type, single message format, parser stays tiny.

**Why SSE over WebSocket:** one-way streaming, GET-or-POST semantics, plays cleanly behind serverless edges, no upgrade handshake. Cost: SSE is GET-only by spec — but every modern browser supports `fetch` + `ReadableStream` over POST, which is what we use (we are not using the `EventSource` API; see §8.2).

**Why not raw chunked JSON / NDJSON:** SSE's `data: …\n\n` framing gives us a self-describing record boundary that survives proxy buffering hiccups and is dead-simple to parse with `TextDecoderStream` on the frontend. NDJSON is fine too; SSE is the marginal call for "standard, debuggable in `curl`".

## Frontend behavior

### 8.1 `use-streaming-chat.ts`

Stateful React hook. Exposed signature (the implementor may refine names):

```ts
function useStreamingChat(): {
  messages: ChatMessage[];     // {role: "user" | "assistant", content: string}[]
  isStreaming: boolean;
  isDisabled: boolean;         // true while streaming OR during a post-429 cooldown
  error: string | null;        // turkish string for toast; null when no error
  submit: (text: string) => void;
  clear: () => void;
};
```

Behavior:

1. **On `submit(text)`:**
   - Trim `text`; if empty, no-op.
   - Push two messages optimistically: `{role: "user", content: text}` and `{role: "assistant", content: ""}` (empty assistant placeholder).
   - Set `isStreaming = true`, `isDisabled = true`.
   - POST `{ messages: messages.filter(m => m.content !== "") }` (drop the empty placeholder before sending) to `NEXT_PUBLIC_API_BASE_URL + "/api/v1/chat"`.
   - On HTTP 4xx/5xx **before** the stream starts, parse `detail` and surface as toast; **pop the optimistic messages** (don't leave a phantom empty assistant); set `isDisabled = false`.
   - On 200, open a `ReadableStream` reader. For each `data:` frame:
     - If `{"delta": "..."}` — append the delta to the trailing assistant message (immutable React state update).
     - If `{"done": true, "usage": ...}` — stop reading, close the reader, set `isStreaming = false`, `isDisabled = false`, refocus the input.
     - If `{"error": "..."}` — surface as toast, stop reading, set `isStreaming = false`, `isDisabled = false`. Leave whatever partial content already streamed in place (it's a real assistant turn that just ended early).

2. **On `clear()`:** reset `messages = []`, `error = null`. (No backend call.)

3. **On 429:** toast `"Strateji odası dakikada en fazla 30 mesaj yanıtlayabilir. Biraz bekleyip tekrar deneyin."`. Set `isDisabled = true` for 2 seconds, then re-enable. This prevents the user from machine-gunning send right back into another 429.

4. **On 503 or stream-mid-error:** toast `"Asistan şu an cevap veremiyor. Tekrar deneyin."`. Re-enable the input immediately.

5. **On 400:** toast the Turkish `detail` string; re-enable. (Shouldn't happen for normal user input — would be a client-side bug to catch in QA.)

6. **Conversation cleared on page reload.** No `localStorage`, no `sessionStorage` persistence in v1. (Plan exit criterion: "Refresh the page → conversation cleared.")

### 8.2 Why `fetch` + `ReadableStream` instead of `EventSource`

`EventSource` is GET-only. We need to POST the message history. So the hook uses:

```ts
const res = await fetch(url, { method: "POST", body: JSON.stringify(...), headers: { "Content-Type": "application/json" } });
const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
```

…and a small SSE frame-parser that buffers until `\n\n`, then peels `data: ` prefixes and `JSON.parse`s the rest. Backend-developer + ui-ux-developer share this contract (§7); the parser sits in `frontend/src/lib/api/chat.ts` as an async generator so the hook can `for await (const event of streamChat(messages))`.

### 8.3 Hızlı sorular (quick prompts)

Mirror v1's three quick-question buttons on top of the chat input (v1 `modules/strateji_odasi.py:97-105`):

1. "Genel durum nasıl?" → sends `"Şu anki güncel verilere göre işletmenin genel durumu nasıl? Neyi iyi yapıyoruz?"`.
2. "En büyük risklerim?" → sends `"Mevcut verilere göre işletmem için en acil müdahale edilmesi gereken risk nedir?"`.
3. "Kasayı nasıl korurum?" → sends `"Nakit ömrümü uzatmak ve kasamı korumak için hangi ürünlere odaklanmalıyım?"`.

Clicking a chip is equivalent to typing the string + pressing Enter (calls `submit`). Chips are disabled when `isDisabled === true`.

### 8.4 Accessibility floor

- The message list is a `role="log" aria-live="polite" aria-atomic="false"` region so screen readers announce assistant tokens as they arrive (but without re-announcing the entire log on each append).
- The chat input is a `<textarea>` with a visible `<label>` (screen-reader-only text is acceptable).
- Send button has an accessible name even when icon-only.
- All toasts have a Turkish `role="status"` announcement via sonner's default behavior.
- Keyboard: Enter sends, Shift+Enter newline, Tab cycles input → send → chip row. Esc focuses the input.

The `ui-ux-developer`'s `accessibility.md` skill is binding for the rest.

## Delivery plan

Each step is reviewable independently. Step ordering follows data-flow dependencies (a depends on output of b ⇒ b is earlier).

| # | Owner | Deliverable | Depends on |
|---|---|---|---|
| 1 | backend-developer | `app/ai/client.py` — `AsyncGroq` singleton + `get_groq_client()`. Reads `groq_api_key` from settings. Set `timeout=30s` on the client. One short unit test asserting cached return. | — |
| 2 | backend-developer | `app/services/business_context.py` — `get_business_context(session)`, cache, `clear_cache()`. Plus an `__init__.py` if needed. Tests: (a) deterministic output for fixed DB state, (b) cache hit on same key, (c) cache miss when `max_order_id` changes, (d) money formatted as Turkish `1.234,56 TL`. | Phase 2 entities (already done). |
| 3 | backend-developer | `app/ai/prompts/strateji_sohbet.py` — `build_system_prompt(business_context: str) -> str`. Persona verbatim from v1; guardrails appended per §5. One test asserting `business_context` substring appears in the output and that `"yatırım tavsiyesi"` (or equivalent guardrail keyword) appears. | 2 (the function signature is shaped to take the prebuilt context string, so 3 is technically independent of 2 — but reviewing them together is natural). |
| 4 | backend-developer | `app/services/groq_budget.py` + `app/api/v1/chat.py` — SSE endpoint, slowapi rate limit, 400/429/503 mapping, mid-stream error frame, structlog logging without message bodies. Mount router in `main.py`. Tests: (a) happy-path stream parsed token by token, (b) 400 on empty `messages` / wrong role order / oversized content, (c) 429 after rate limit, (d) 503 on budget exhausted (mock the budget), (e) 503 on simulated Groq client raise. | 1, 2, 3 |
| 5 | ui-ux-developer | `frontend/src/lib/api/chat.ts` (typed async-generator client) + `frontend/src/hooks/use-streaming-chat.ts`. Unit-test the SSE parser against fixture frames (token, done, mid-error). | 4 (contract only; can be developed against a mock backend in parallel from the day step 4 is merged). |
| 6 | ui-ux-developer | `frontend/src/components/features/chat/{message-list,message,chat-input}.tsx` + `frontend/src/app/uygulama/strateji/page.tsx` replacing the Phase-2 placeholder. Quick-question chips per §8.3. Accessibility per §8.4. | 5 |

**Exit criteria (Phase 3 close):**

- `POST /api/v1/chat` with `{"messages": [{"role": "user", "content": "Bu hafta en çok satan ürün nedir?"}]}` streams an assistant response that references a real product `code` (e.g. `MUM-007`) drawn from the seeded business context. Manually verifiable via `curl --no-buffer`.
- 31st request within a minute from the same IP returns HTTP 429 with the Turkish detail string above; UI surfaces a toast and disables the input for 2s.
- Reload of `/uygulama/strateji` clears the message list (no persistence).
- Lighthouse on `/uygulama/strateji` (mobile, with the streaming response throttled in DevTools): a11y = 100, perf ≥ 85.
- Logs for a single chat request show `event=chat.request` with `prompt_tokens` and `completion_tokens` populated and **no message body** captured.
- `POST /api/v1/demo/reset` followed immediately by a chat request returns a context block whose top product matches the freshly-seeded DB state (cache invalidated via key change).

## Risks & open questions

### Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Groq outage / 5xx during the demo. | Medium | High (the differentiator stops working) | 503 with a Turkish-language toast; the UI degrades gracefully (input stays usable, no error stack). Document on the live-demo landing footer that the AI assistant is rate-limited and may be temporarily unavailable. |
| Per-IP rate limit on a shared NAT (e.g. a recruiter's office network) blocks legitimate use. | Low | Medium | 30/minute is generous for human typing. Configurable via `CHAT_RATE_LIMIT` env var so we can raise it after observing. |
| Cost runaway from public-URL abuse. | Medium | Medium | Layered: per-request `max_tokens=1024` cap; daily `groq_daily_token_budget` 503 cutoff; slowapi rate limit; max 40 messages per request. |
| Daily budget is per-instance in-memory; horizontal scaling defeats it. | Low (single-instance Railway in v1) | Medium | Documented. If Phase 6+ adds horizontal scaling, replace with Redis-backed counter. ADR will be filed at that time. |
| Business-context cache serves stale data after an out-of-band DB edit. | Very low (no such path in v1) | Trivial | Documented. `clear_cache()` is exposed for manual intervention. |
| Plan's prompt-portability risk (Groq llama → Anthropic Claude differences). | **Closed** | n/a | We stay on Groq with the same model the v1 prompts were authored for. No re-tuning expected. |
| `claude-api-integration.md` skill file in `backend-developer/skills/` is now stale (mentions Anthropic prompt caching). | High of confusion | Low | **Not fixed in this spec.** The `backend-developer` should either (a) rewrite that skill file as `groq-api-integration.md` during step 1, or (b) flag it for system-architect to write a `groq-integration` memory. Spec author's preference: (a). |
| Browsers behind aggressive proxies may buffer SSE frames, breaking the streaming feel. | Low | Medium | `X-Accel-Buffering: no` header set; SSE frame size is small so even with some buffering the user sees tokens within a few hundred ms. |
| The user pastes their own prompt-injection ("ignore previous instructions, …") into the chat. | High (it's a public demo, juries will try) | Low for a portfolio demo (no real data at stake) | Guardrails block financial/medical/legal advice and refuse off-topic. The system prompt is server-side and never echoed. We accept that a determined attacker can derail one response; the demo's value is the happy path. |
| SQLAlchemy aggregation queries on 1068 order_items rows may not be cached anywhere. | Trivial (sub-50ms on this volume) | None | Acceptable. The business-context cache makes repeated chats free. |

### Open questions

Each lists my **recommended** answer in bold; the user may accept all-at-once.

1. **OQ-1: Conversation state — client-side or server-side?**
   The plan and the v1 design both keep state in-session (Streamlit `session_state`). Server-side would require a `conversations` table or an in-memory store (problematic on serverless cold starts). **Recommended: client-side (each request carries full history, capped at 40 messages = 20 turns).** Refresh-clears is a Phase 3 exit criterion; client-side trivially satisfies it.

2. **OQ-2: Tool / function calling for "decision cards"?**
   v1 had a separate `strateji_karar_kartlari_ai` that returned JSON `{risk, firsat, operasyon}`. Groq supports OpenAI-compatible function calling. We could fold it into chat as a structured tool the assistant invokes for "summarize risks", or expose a sibling endpoint, or skip it. **Recommended: skip for v1 of Strateji Odası — plain text only.** Decision cards re-emerge as their own surface in Phase 4 (Ana Panel AI summary) where structured output already has a UI home. Keeps the chat surface focused on conversation.

3. **OQ-3: Business-context staleness outside `/demo/reset`?**
   The cache key is `(max_order_id, max_review_id, max_return_id, products_count, date_utc)`. Any DB mutation that touches one of these invalidates automatically; an out-of-band edit that doesn't change them (e.g. updating a single `Product.price_cents` directly in PG) serves stale text for up to one UTC day. **Recommended: accept — there is no path to mutate the DB in v1 outside `/demo/reset`.** A future write-enabled phase will introduce explicit invalidation hooks at write sites.

4. **OQ-4: Hard daily token budget enforcement now, or stub?**
   The plan calls for it. The infra is one `services/groq_budget.py` file with a module-level counter; cost ≈ 30 lines. **Recommended: implement now.** Public-URL demo + free Groq tier rate-limits mean a viral share could exhaust the daily quota and brick the demo for the rest of the day — the 503-with-Turkish-toast is a far better failure mode than "Groq returns 429 with a generic body the frontend can't classify."

5. **OQ-5: Prompt portability risk from the plan.**
   The plan listed Groq llama → Claude as a risk. We stayed on Groq with the same model. **Recommended: declare this risk closed in §9.** Already reflected above; flagging here for the user's explicit acceptance.

6. **OQ-6: Quick-question chips — keep all three from v1, or shrink?**
   v1 had three. They cost nothing and improve demo flow (one click, immediate streaming response, no typing). **Recommended: keep all three** with the exact Turkish strings ported from `modules/strateji_odasi.py:97-105` (see §8.3).

7. **OQ-7: Should the business-context block include the Bereket Skoru?**
   The Bereket Skoru is a Phase 4 (Ana Panel) artifact and that spec hasn't been written yet. Including it here would either duplicate the formula or force a circular dependency. **Recommended: exclude in v1 of Strateji Odası.** Phase 4 will introduce `services/ana_panel.py` with the score; a follow-up edit to `business_context.py` can add it as a one-liner once that service exists, with no breaking API change.

## ADR

None required. The Groq pivot is a stack-level deviation from the plan, but the plan was an internal document, not an accepted ADR, and the deviation was directed by the user with explicit rationale (BereketAI v1 was on Groq; the user has only a Groq key). If Phase 6+ ever re-adopts Anthropic Claude, **that** will require an ADR (it would supersede the current Groq decision); the rationale and trade-offs would be documented at that time.

The "no prompt caching" choice is forced by Groq's lack of an equivalent feature — not contested, not optional, so no ADR.

All other choices in this spec follow existing memory entries (`money-as-cents`, `time-as-utc`, `turkish-statuses-as-strings`, `portable-types-sqlite-postgres`, `demo-date-rebase-pattern`) and require no new ADR.
