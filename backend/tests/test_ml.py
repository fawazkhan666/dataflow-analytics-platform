"""Unit tests for the pure ML functions (no DB, no HTTP)."""
from datetime import date, timedelta

import pytest

from app.services.exceptions import ValidationError
from app.services.ml import forecast_series, zscore_anomalies


def make_series(values: list[float]) -> list[tuple[date, float]]:
    start = date(2026, 1, 1)
    return [(start + timedelta(days=i), v) for i, v in enumerate(values)]


def test_zscore_flags_outlier():
    series = make_series([100, 102, 98, 101, 99, 100, 500, 103, 97, 100])
    result = zscore_anomalies(series, threshold=2.5)
    assert result.anomalies == 1
    flagged = [p for p in result.points if p.is_anomaly]
    assert flagged[0].value == 500
    assert flagged[0].zscore > 2.5


def test_zscore_no_anomalies_in_flat_series():
    result = zscore_anomalies(make_series([50.0] * 10))
    assert result.anomalies == 0
    assert result.std == 0


def test_forecast_short_series_uses_linear_trend():
    result = forecast_series(make_series([10, 20, 30, 40, 50]), horizon=3)
    assert result.method == "linear-trend"
    forecast_points = [p for p in result.points if p.kind == "forecast"]
    assert len(forecast_points) == 3
    # trend continues upward
    assert forecast_points[0].value > 50


def test_forecast_long_series_uses_holt_winters():
    values = [100 + i * 5 + (10 if i % 7 == 0 else 0) for i in range(30)]
    result = forecast_series(make_series(values), horizon=7)
    assert result.method == "holt-winters"
    assert len([p for p in result.points if p.kind == "forecast"]) == 7
    assert all(p.value >= 0 for p in result.points)


def test_forecast_days_are_consecutive():
    result = forecast_series(make_series([1, 2, 3]), horizon=2)
    days = [p.day for p in result.points]
    assert days == sorted(days)
    assert days[-1] == "2026-01-05"  # 3 history days + 2 forecast days


def test_forecast_empty_series_raises():
    with pytest.raises(ValidationError):
        forecast_series([], horizon=5)
