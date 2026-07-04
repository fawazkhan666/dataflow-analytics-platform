from fastapi import APIRouter, Depends, Query

from app.api.deps import get_ml_service, require_any_role
from app.schemas.ml import AnomalyResponse, ForecastResponse
from app.services.ml import MlService

router = APIRouter(
    prefix="/ml", tags=["ml"], dependencies=[Depends(require_any_role)]
)


@router.get("/anomalies", response_model=AnomalyResponse)
async def detect_anomalies(
    threshold: float = Query(2.5, ge=1.0, le=5.0),
    service: MlService = Depends(get_ml_service),
) -> AnomalyResponse:
    return await service.anomalies(threshold)


@router.get("/forecast", response_model=ForecastResponse)
async def forecast(
    horizon: int = Query(14, ge=1, le=60),
    service: MlService = Depends(get_ml_service),
) -> ForecastResponse:
    return await service.forecast(horizon)
