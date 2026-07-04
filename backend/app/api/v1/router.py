from fastapi import APIRouter

from app.api.v1 import (
    audit,
    auth,
    dashboard,
    dataset_insights,
    datasets,
    features,
    ml,
    monitoring,
    pipeline_runs,
    quality,
    users,
    warehouse,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(datasets.router)
api_router.include_router(dataset_insights.router)
api_router.include_router(pipeline_runs.router)
api_router.include_router(warehouse.router)
api_router.include_router(quality.router)
api_router.include_router(dashboard.router)
api_router.include_router(monitoring.router)
api_router.include_router(audit.router)
api_router.include_router(features.router)
api_router.include_router(ml.router)
