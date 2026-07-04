"""ML integration: anomaly detection (z-score) and time-series forecasting.

The math lives in pure functions over (day, value) series so it is unit-testable;
MlService just feeds them warehouse data.
"""
import math
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.schemas.ml import (
    AnomalyPoint,
    AnomalyResponse,
    ForecastPoint,
    ForecastResponse,
)
from app.services.exceptions import ValidationError

logger = get_logger(__name__)

Series = list[tuple[date, float]]


def zscore_anomalies(series: Series, threshold: float = 2.5) -> AnomalyResponse:
    """Flag points whose global z-score exceeds the threshold."""
    values = [v for _, v in series]
    n = len(values)
    mean = sum(values) / n if n else 0.0
    variance = sum((v - mean) ** 2 for v in values) / n if n else 0.0
    std = math.sqrt(variance)

    points = []
    anomalies = 0
    for day, value in series:
        z = (value - mean) / std if std > 0 else 0.0
        is_anomaly = abs(z) > threshold
        anomalies += is_anomaly
        points.append(
            AnomalyPoint(
                day=day.isoformat(),
                value=round(value, 2),
                zscore=round(z, 3),
                is_anomaly=is_anomaly,
            )
        )
    return AnomalyResponse(
        metric="daily_revenue",
        threshold=threshold,
        mean=round(mean, 2),
        std=round(std, 2),
        points=points,
        anomalies=anomalies,
    )


def _linear_forecast(series: Series, horizon: int) -> list[float]:
    """Least-squares trend fallback for short series."""
    n = len(series)
    values = [v for _, v in series]
    if n == 1:
        return [values[0]] * horizon
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(values) / n
    denom = sum((x - mean_x) ** 2 for x in xs) or 1.0
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values, strict=False)) / denom
    intercept = mean_y - slope * mean_x
    return [max(0.0, intercept + slope * (n + i)) for i in range(horizon)]


def forecast_series(series: Series, horizon: int = 14) -> ForecastResponse:
    """Holt-Winters exponential smoothing (statsmodels), falling back to a
    linear trend when the series is too short for the model."""
    if not series:
        raise ValidationError("Not enough data to forecast — run the pipeline first")

    series = sorted(series)
    method = "linear-trend"
    predicted: list[float]

    if len(series) >= 10:
        try:
            from statsmodels.tsa.holtwinters import ExponentialSmoothing

            model = ExponentialSmoothing(
                [v for _, v in series], trend="add", initialization_method="estimated"
            ).fit()
            predicted = [max(0.0, float(v)) for v in model.forecast(horizon)]
            method = "holt-winters"
        except Exception:
            logger.warning("holt_winters_failed_falling_back")
            predicted = _linear_forecast(series, horizon)
    else:
        predicted = _linear_forecast(series, horizon)

    last_day = series[-1][0]
    points = [
        ForecastPoint(day=d.isoformat(), value=round(v, 2), kind="history")
        for d, v in series
    ] + [
        ForecastPoint(
            day=(last_day + timedelta(days=i + 1)).isoformat(),
            value=round(v, 2),
            kind="forecast",
        )
        for i, v in enumerate(predicted)
    ]
    return ForecastResponse(
        metric="daily_revenue", method=method, horizon=horizon, points=points
    )


class MlService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _daily_revenue(self) -> Series:
        try:
            result = await self.db.execute(
                text(
                    """
                    SELECT d.full_date AS day, sum(f.total_amount)::float AS revenue
                    FROM warehouse.fact_sales f
                    JOIN warehouse.dim_date d ON d.date_key = f.date_key
                    GROUP BY d.full_date
                    ORDER BY d.full_date
                    """
                )
            )
            return [(row.day, float(row.revenue)) for row in result.all()]
        except Exception:
            return []

    async def anomalies(self, threshold: float) -> AnomalyResponse:
        series = await self._daily_revenue()
        if not series:
            raise ValidationError(
                "No warehouse data yet — ingest a sales dataset first"
            )
        return zscore_anomalies(series, threshold)

    async def forecast(self, horizon: int) -> ForecastResponse:
        return forecast_series(await self._daily_revenue(), horizon)
