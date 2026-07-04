"""Warehouse explorer endpoints: star-schema tables, row counts, and samples."""
from fastapi import APIRouter, Depends, Query

from app.api.deps import get_warehouse_service, require_any_role
from app.services.warehouse import WarehouseService

router = APIRouter(
    prefix="/warehouse", tags=["warehouse"], dependencies=[Depends(require_any_role)]
)


@router.get("/tables")
async def list_warehouse_tables(
    service: WarehouseService = Depends(get_warehouse_service),
) -> list[dict]:
    return await service.list_tables()


@router.get("/tables/{table_name}/sample")
async def sample_warehouse_table(
    table_name: str,
    limit: int = Query(25, ge=1, le=100),
    service: WarehouseService = Depends(get_warehouse_service),
) -> dict:
    return await service.sample(table_name, limit)
