from pydantic import BaseModel


class AnomalyPoint(BaseModel):
    day: str
    value: float
    zscore: float
    is_anomaly: bool


class AnomalyResponse(BaseModel):
    metric: str
    threshold: float
    mean: float
    std: float
    points: list[AnomalyPoint]
    anomalies: int


class ForecastPoint(BaseModel):
    day: str
    value: float
    kind: str  # history | forecast


class ForecastResponse(BaseModel):
    metric: str
    method: str
    horizon: int
    points: list[ForecastPoint]
