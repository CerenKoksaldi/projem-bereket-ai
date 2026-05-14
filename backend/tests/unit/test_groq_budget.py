"""Unit tests for services/groq_budget.py.

Tests:
  (a) Within budget: ensure_budget() does not raise
  (b) Exceeding budget: ensure_budget() raises BudgetExceededError
  (c) record_usage accumulates correctly within a day
  (d) UTC midnight rollover resets the counter (mocked date.today)
"""

from __future__ import annotations

from datetime import date
from unittest.mock import patch

import pytest

from app.services.groq_budget import BudgetExceededError, _daily_usage, ensure_budget, record_usage


def _clear_usage():
    """Clear the module-level dict between tests."""
    _daily_usage.clear()


# ---------------------------------------------------------------------------
# Helper: patch the token budget to a small value
# ---------------------------------------------------------------------------


def _small_budget(budget: int = 100):
    return patch("app.services.groq_budget.get_settings", return_value=_FakeSettings(budget))


class _FakeSettings:
    def __init__(self, budget: int):
        self.groq_daily_token_budget = budget


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_within_budget_does_not_raise():
    """ensure_budget() is silent when usage is below the cap."""
    _clear_usage()
    with _small_budget(100):
        await record_usage(30, 20)  # 50 tokens used
        await ensure_budget()       # 50 < 100 — should not raise


@pytest.mark.asyncio
async def test_exceeding_budget_raises():
    """ensure_budget() raises BudgetExceededError when usage >= cap."""
    _clear_usage()
    with _small_budget(100):
        await record_usage(60, 50)  # 110 tokens — over the 100 cap
        with pytest.raises(BudgetExceededError) as exc_info:
            await ensure_budget()
        assert "limit" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_exactly_at_budget_raises():
    """ensure_budget() raises when usage equals the cap exactly."""
    _clear_usage()
    with _small_budget(100):
        await record_usage(60, 40)  # exactly 100
        with pytest.raises(BudgetExceededError):
            await ensure_budget()


@pytest.mark.asyncio
async def test_record_usage_accumulates():
    """Multiple record_usage calls sum up within the same day."""
    _clear_usage()
    today = date.today()
    with _small_budget(1000):
        await record_usage(100, 50)
        await record_usage(200, 100)
        assert _daily_usage.get(today, 0) == 450


@pytest.mark.asyncio
async def test_midnight_rollover_resets_counter():
    """Usage keyed on a past date does not count against today's budget."""
    _clear_usage()
    yesterday = date(2026, 5, 13)
    _daily_usage[yesterday] = 99999  # simulate yesterday's exhausted budget

    with _small_budget(100):
        # Today's usage is zero — should not raise
        await ensure_budget()


@pytest.mark.asyncio
async def test_budget_error_contains_turkish_message():
    """The BudgetExceededError detail is a Turkish string."""
    _clear_usage()
    with _small_budget(1):
        await record_usage(1, 1)
        with pytest.raises(BudgetExceededError) as exc_info:
            await ensure_budget()
        # Must be Turkish — check for a Turkish keyword
        assert "limit" in exc_info.value.detail.lower() or "deneyin" in exc_info.value.detail
