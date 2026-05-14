"""Unit tests: date rebase logic in seeds.seeder.

Confirms that:
1. The rebase delta is a single shared value derived from max(order_date).
2. After applying the delta, max(order_date) in the seeded data equals today_utc.date().
"""

import datetime
from zoneinfo import ZoneInfo

import pytest

from seeds.seeder import (
    compute_rebase_delta,
    parse_datetime_istanbul_to_utc,
    read_csv,
    rebase_datetime,
)

UTC = ZoneInfo("UTC")


def test_delta_is_whole_days():
    """compute_rebase_delta returns a timedelta with no sub-day component."""
    order_rows = read_csv("orders.csv")
    delta = compute_rebase_delta(order_rows)
    assert delta.seconds == 0
    assert delta.microseconds == 0
    assert delta.days >= 0


def test_max_order_date_after_rebase_equals_today():
    """After rebasing, the latest order_date must equal today in UTC."""
    order_rows = read_csv("orders.csv")
    delta = compute_rebase_delta(order_rows)

    rebased_dates = []
    for row in order_rows:
        raw = row.get("order_date", "").strip()
        if not raw:
            continue
        dt_utc = parse_datetime_istanbul_to_utc(raw)
        rebased_dt = rebase_datetime(dt_utc, delta)
        rebased_dates.append(rebased_dt.date())

    max_rebased = max(rebased_dates)
    today_utc = datetime.datetime.now(UTC).date()
    assert max_rebased == today_utc, (
        f"Expected rebased max order_date == {today_utc}, got {max_rebased}"
    )


def test_single_shared_delta_preserves_relative_order():
    """All rows use the same delta — relative ordering between dates is preserved."""
    order_rows = read_csv("orders.csv")
    delta = compute_rebase_delta(order_rows)

    original_dates = []
    rebased_dates = []
    for row in order_rows[:20]:  # sample first 20 rows
        raw = row.get("order_date", "").strip()
        if not raw:
            continue
        dt_utc = parse_datetime_istanbul_to_utc(raw)
        original_dates.append(dt_utc)
        rebased_dates.append(rebase_datetime(dt_utc, delta))

    # The sort order of original dates must equal that of rebased dates
    assert sorted(original_dates) == sorted(d - delta for d in sorted(rebased_dates))
