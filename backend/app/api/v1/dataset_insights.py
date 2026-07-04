"""Per-dataset analytics: profiling, statistics, preview, and explainable ML
insights (anomalies, forecasting, correlations, drift, recommendations).

All endpoints operate on the dataset's actual ingested data — nothing is mocked.
Responses are computed from a cached DataFrame parse of the raw-zone file.
"""
import uuid

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_insights_service, require_any_role
from app.services.insights import InsightsService

router = APIRouter(
    prefix="/datasets",
    tags=["dataset-insights"],
    dependencies=[Depends(require_any_role)],
)


@router.get("/{dataset_id}/profile")
async def dataset_profile(
    dataset_id: uuid.UUID,
    service: InsightsService = Depends(get_insights_service),
) -> dict:
    """Dataset overview: shape, schema, missing/duplicates, auto summary."""
    return await service.profile(dataset_id)


@router.get("/{dataset_id}/statistics")
async def dataset_statistics(
    dataset_id: uuid.UUID,
    service: InsightsService = Depends(get_insights_service),
) -> dict:
    """Column-level statistics: distributions, frequencies, time ranges."""
    return await service.statistics(dataset_id)


@router.get("/{dataset_id}/preview")
async def dataset_preview(
    dataset_id: uuid.UUID,
    rows: int = Query(50, ge=1, le=200),
    service: InsightsService = Depends(get_insights_service),
) -> dict:
    """Sample records from the ingested file."""
    return await service.preview(dataset_id, rows)


@router.get("/{dataset_id}/ml-insights")
async def dataset_ml_insights(
    dataset_id: uuid.UUID,
    target: str | None = Query(None, max_length=128),
    service: InsightsService = Depends(get_insights_service),
) -> dict:
    """Combined ML view: correlations, anomalies, drift, recommendations,
    and feature importance when a target column is selected."""
    return await service.ml_insights(dataset_id, target)


@router.get("/{dataset_id}/anomalies")
async def dataset_anomalies(
    dataset_id: uuid.UUID,
    threshold: float = Query(3.0, ge=1.0, le=6.0),
    service: InsightsService = Depends(get_insights_service),
) -> dict:
    """z-score / IQR outliers per numeric column + daily-volume anomalies."""
    return await service.anomalies(dataset_id, threshold)


@router.get("/{dataset_id}/forecast")
async def dataset_forecast(
    dataset_id: uuid.UUID,
    date_col: str | None = Query(None, max_length=128),
    value_col: str | None = Query(None, max_length=128),
    horizon: int = Query(14, ge=1, le=60),
    service: InsightsService = Depends(get_insights_service),
) -> dict:
    """Moving-average + trend forecast over a daily aggregate."""
    return await service.forecast(dataset_id, date_col, value_col, horizon)
