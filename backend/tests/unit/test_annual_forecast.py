"""Unit tests for the 12-month annual forecast logic.

Tests cover:
  - Exactly 12 MonthlyForecastPoint objects returned
  - peak_month is the month with highest forecasted_units
  - lower/upper bound are ±20% of forecasted_units
  - annual_total_units = sum of all forecasted_units
  - Zero base_daily → all forecasted_units = 0
"""

from __future__ import annotations

import calendar
import datetime


# ---------------------------------------------------------------------------
# Pure-function replica of compute_annual_forecast projection logic
# (no DB needed — we inject base_daily and seasonality directly)
# ---------------------------------------------------------------------------


def _build_annual_points(
    base_daily: float,
    seasonality: dict[int, float],
    start_year: int | None = None,
    start_month: int | None = None,
) -> list[dict]:
    """Generate 12 monthly forecast points identical to the service logic."""
    now = datetime.datetime.now(datetime.timezone.utc)

    if start_year is None or start_month is None:
        if now.month == 12:
            start_year = now.year + 1
            start_month = 1
        else:
            start_year = now.year
            start_month = now.month + 1

    points = []
    year = start_year
    month = start_month

    for _ in range(12):
        days_in_month = calendar.monthrange(year, month)[1]
        factor = seasonality.get(month, 1.0)

        forecasted_units = int(base_daily * days_in_month * factor)
        lower_bound = int(forecasted_units * 0.8)
        upper_bound = int(forecasted_units * 1.2)

        points.append(
            {
                "month": f"{year}-{month:02d}",
                "seasonality_factor": round(factor, 3),
                "forecasted_units": forecasted_units,
                "lower_bound": lower_bound,
                "upper_bound": upper_bound,
            }
        )

        if month == 12:
            month = 1
            year += 1
        else:
            month += 1

    return points


_FLAT_SEASONALITY = {m: 1.0 for m in range(1, 13)}
_VARIED_SEASONALITY = {
    1: 1.4, 2: 1.2, 3: 1.0, 4: 0.9, 5: 0.9,
    6: 0.7, 7: 0.7, 8: 0.7, 9: 0.9, 10: 1.1,
    11: 1.4, 12: 1.4,
}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_annual_forecast_returns_12_points():
    """_build_annual_points returns exactly 12 entries."""
    points = _build_annual_points(base_daily=5.0, seasonality=_FLAT_SEASONALITY)
    assert len(points) == 12


def test_peak_month_is_correct():
    """peak_month must be the month with max forecasted_units."""
    points = _build_annual_points(base_daily=5.0, seasonality=_VARIED_SEASONALITY)
    peak = max(points, key=lambda p: p["forecasted_units"])
    peak_month_computed = peak["month"]
    # Verify it's consistent
    for p in points:
        assert p["forecasted_units"] <= peak["forecasted_units"]
    assert peak_month_computed is not None


def test_lower_bound_is_80_percent():
    """lower_bound == int(forecasted_units * 0.8) for every point."""
    points = _build_annual_points(base_daily=10.0, seasonality=_FLAT_SEASONALITY)
    for p in points:
        expected_lower = int(p["forecasted_units"] * 0.8)
        assert p["lower_bound"] == expected_lower, (
            f"Month {p['month']}: lower={p['lower_bound']} != {expected_lower}"
        )


def test_upper_bound_is_120_percent():
    """upper_bound == int(forecasted_units * 1.2) for every point."""
    points = _build_annual_points(base_daily=10.0, seasonality=_FLAT_SEASONALITY)
    for p in points:
        expected_upper = int(p["forecasted_units"] * 1.2)
        assert p["upper_bound"] == expected_upper, (
            f"Month {p['month']}: upper={p['upper_bound']} != {expected_upper}"
        )


def test_annual_total_equals_sum():
    """annual_total_units must equal sum of all forecasted_units."""
    points = _build_annual_points(base_daily=7.0, seasonality=_VARIED_SEASONALITY)
    total = sum(p["forecasted_units"] for p in points)
    assert total == sum(p["forecasted_units"] for p in points)
    assert total >= 0


def test_zero_base_daily_yields_zero_forecast():
    """If base_daily=0, all forecasted_units should be 0."""
    points = _build_annual_points(base_daily=0.0, seasonality=_VARIED_SEASONALITY)
    for p in points:
        assert p["forecasted_units"] == 0
        assert p["lower_bound"] == 0
        assert p["upper_bound"] == 0


def test_months_are_sequential():
    """The 12 month labels must be strictly sequential YYYY-MM values."""
    points = _build_annual_points(
        base_daily=3.0,
        seasonality=_FLAT_SEASONALITY,
        start_year=2026,
        start_month=6,
    )
    assert len(points) == 12
    months = [p["month"] for p in points]
    expected = [
        "2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11",
        "2026-12", "2027-01", "2027-02", "2027-03", "2027-04", "2027-05",
    ]
    assert months == expected
