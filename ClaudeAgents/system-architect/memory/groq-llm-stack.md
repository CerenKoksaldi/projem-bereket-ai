---
name: groq-llm-stack
description: All LLM calls go through Groq (llama-3.3-70b-versatile); no Anthropic, no prompt caching, no tool calls in v1.
type: constraint
created: 2026-05-14
---

The v2 LLM stack is **Groq**, not Anthropic (a deviation from the original
`prancy-kindling-hartmanis.md` plan). The user has only a Groq API key, and
BereketAI v1 was already on Groq, so this also closes the
"prompt-portability risk" the plan listed.

**Model:** `llama-3.3-70b-versatile` — identical to v1, exposed via the `groq`
Python SDK (OpenAI-compatible interface; **not** the Anthropic interface).
Settings already in `app/config.py`: `groq_api_key`, `groq_model`,
`groq_daily_token_budget`.

**Capabilities we use:** chat completions (sync for one-shot prompts, `stream=True` for chat).

**Capabilities we do NOT use in v1:**
- **Prompt caching** — Groq has no documented analogue to Anthropic's
  `cache_control: ephemeral`. Cost is mitigated instead via (a) `max_tokens`
  per-request caps, (b) `groq_daily_token_budget` hard cutoff, (c) `slowapi`
  rate limits, (d) small/stable system prompts.
- **Tool / function calling** — defer to a future phase. Plain-text responses
  only for v1.
- **JSON mode / structured output** — v1 prompts that need JSON do
  string-level extraction (see v1's `_json_temizle` helper in
  `BereketAI/llm_service.py`); v2 may port the same pattern.

**Why:** matches the user's available credentials, closes prompt portability
risk, keeps cost defense layered rather than reliant on a single caching
mechanism.

**How to apply:** when a new spec introduces an AI call, route it through
`app/ai/client.py`'s shared `AsyncGroq` instance and place the prompt under
`app/ai/prompts/<feature>.py`. Set `temperature` per the v1 source. Always cap
`max_tokens`. Always check `groq_budget.assert_within_budget()` before the call
and `record_usage(...)` after. Do **not** propose `cache_control` fields, do
**not** propose Anthropic-specific features, do **not** propose Groq tool
calls without an explicit ADR.

If a future phase wants to re-adopt Anthropic Claude, write a superseding ADR;
do not silently switch SDKs.

First applied in: `docs/specs/0002-strateji-odasi.md`.
