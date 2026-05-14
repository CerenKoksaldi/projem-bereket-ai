"""Daily token-budget tracker for Groq API calls.

In-process, single-instance counter.  Resets at UTC midnight automatically
because the running total is keyed on ``date.today()`` (UTC).

Usage pattern in ``api/v1/chat.py``:
    await ensure_budget()          # raises BudgetExceededError if over limit
    … call Groq …
    await record_usage(pt, ct)     # increment after stream completes

This is per-process and in-memory only.  On a multi-instance deploy the budget
is per-instance × instance count — documented as an accepted risk in spec 0002
§9 (single Railway instance for v1).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import structlog

from app.config import get_settings

log = structlog.get_logger()

# Module-level storage: { date: total_tokens_int }
_daily_usage: dict[date, int] = {}


class BudgetExceededError(Exception):
    """Raised by ``ensure_budget()`` when today's token spend hits the cap."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def _today_utc() -> date:
    return datetime.now(UTC).date()


async def ensure_budget() -> None:
    """Raise ``BudgetExceededError`` if today's token spend is at/over the cap.

    Must be called BEFORE every Groq call.
    """
    budget = get_settings().groq_daily_token_budget
    today = _today_utc()
    used = _daily_usage.get(today, 0)

    if used >= budget:
        log.warning(
            "groq_budget.exceeded",
            used=used,
            budget=budget,
            date=today.isoformat(),
        )
        raise BudgetExceededError(
            "Günlük yapay zekâ kullanım limiti doldu. Yarın tekrar deneyin."
        )


async def record_usage(prompt_tokens: int, completion_tokens: int) -> None:
    """Increment today's token counter after a successful Groq call."""
    today = _today_utc()
    total = prompt_tokens + completion_tokens
    _daily_usage[today] = _daily_usage.get(today, 0) + total

    log.debug(
        "groq_budget.recorded",
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        daily_total=_daily_usage[today],
        date=today.isoformat(),
    )
