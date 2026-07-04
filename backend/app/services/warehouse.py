"""Warehouse explorer: browse the star schema (tables, row counts, samples).

Only the allowlisted warehouse tables below can be queried — table names are
never taken from user input unchecked.
"""
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.exceptions import NotFoundError


@dataclass(frozen=True)
class WarehouseTable:
    name: str  # schema-qualified
    kind: str  # fact | dimension | report
    description: str


WAREHOUSE_TABLES: dict[str, WarehouseTable] = {
    t.name: t
    for t in [
        WarehouseTable(
            "warehouse.fact_sales", "fact",
            "Sales order lines — one row per product per order.",
        ),
        WarehouseTable(
            "warehouse.fact_orders", "fact",
            "Orders — one row per order, aggregated from line items.",
        ),
        WarehouseTable(
            "warehouse.dim_date", "dimension",
            "Calendar dimension (year/quarter/month/day, weekend flag).",
        ),
        WarehouseTable(
            "warehouse.dim_product", "dimension",
            "Product master — Type 1 upsert on the natural key.",
        ),
        WarehouseTable(
            "warehouse.dim_customer", "dimension",
            "Customer master — SCD Type 2, full change history.",
        ),
        WarehouseTable(
            "warehouse.dim_region", "dimension",
            "Region rollup (Americas / EMEA / APAC / Other).",
        ),
        WarehouseTable(
            "warehouse.rpt_daily_revenue", "report",
            "Materialized view: revenue, orders, and units per day.",
        ),
        WarehouseTable(
            "warehouse.rpt_category_revenue", "report",
            "Materialized view: revenue by product category.",
        ),
        WarehouseTable(
            "warehouse.rpt_region_revenue", "report",
            "Materialized view: order revenue by region.",
        ),
    ]
}


class WarehouseService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_tables(self) -> list[dict]:
        tables = []
        for table in WAREHOUSE_TABLES.values():
            try:
                row_count = (
                    await self.db.execute(text(f"SELECT count(*) FROM {table.name}"))
                ).scalar_one()
            except Exception:
                row_count = None  # schema not migrated yet (e.g. unit tests)
            tables.append(
                {
                    "name": table.name,
                    "kind": table.kind,
                    "description": table.description,
                    "row_count": row_count,
                }
            )
        return tables

    async def sample(self, name: str, limit: int = 25) -> dict:
        # Accept either "fact_sales" or "warehouse.fact_sales".
        qualified = name if name.startswith("warehouse.") else f"warehouse.{name}"
        table = WAREHOUSE_TABLES.get(qualified)
        if table is None:
            raise NotFoundError(f"Unknown warehouse table '{name}'")
        try:
            result = await self.db.execute(
                text(f"SELECT * FROM {table.name} LIMIT :limit").bindparams(limit=limit)
            )
            columns = list(result.keys())
            rows = [
                [None if v is None else str(v) for v in row] for row in result.all()
            ]
        except Exception:
            columns, rows = [], []
        return {"name": table.name, "columns": columns, "rows": rows}
