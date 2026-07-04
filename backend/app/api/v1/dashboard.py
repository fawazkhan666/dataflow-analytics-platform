from fastapi import APIRouter, Depends, Query

from app.api.deps import get_dashboard_service, get_storage, require_any_role
from app.core.logging import get_logger
from app.schemas.dashboard import DashboardStats, RowsByDay, RunsByDay
from app.services.dashboard import DashboardService
from app.services.storage import StorageService

logger = get_logger(__name__)

router = APIRouter(
    prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(require_any_role)]
)


@router.get("/stats", response_model=DashboardStats)
async def dashboard_stats(
    service: DashboardService = Depends(get_dashboard_service),
    storage: StorageService = Depends(get_storage),
) -> DashboardStats:
    try:
        storage_bytes = storage.total_raw_bytes()
    except Exception:
        logger.warning("storage_stats_unavailable")
        storage_bytes = 0
    return await service.stats(storage_bytes)


@router.get("/runs-by-day", response_model=list[RunsByDay])
async def runs_by_day(
    days: int = Query(14, ge=1, le=90),
    service: DashboardService = Depends(get_dashboard_service),
) -> list[RunsByDay]:
    return await service.runs_by_day(days)


@router.get("/rows-by-day", response_model=list[RowsByDay])
async def rows_by_day(
    days: int = Query(14, ge=1, le=90),
    service: DashboardService = Depends(get_dashboard_service),
) -> list[RowsByDay]:
    return await service.rows_by_day(days)


@router.get("/warehouse-summary")
async def warehouse_summary(
    service: DashboardService = Depends(get_dashboard_service),
) -> dict:
    return await service.warehouse_summary()
