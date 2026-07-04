"""Aggregated stats for the dashboard, read from app tables and the warehouse."""
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import Dataset, DatasetStatus
from app.models.pipeline_run import PipelineRun, RunStatus
from app.schemas.dashboard import DashboardStats, RowsByDay, RunsByDay


class DashboardService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def stats(self, storage_bytes: int) -> DashboardStats:
        total_datasets = (
            await self.db.execute(select(func.count(Dataset.id)))
        ).scalar_one()
        datasets_ready = (
            await self.db.execute(
                select(func.count(Dataset.id)).where(
                    Dataset.status == DatasetStatus.READY
                )
            )
        ).scalar_one()
        total_runs = (
            await self.db.execute(select(func.count(PipelineRun.id)))
        ).scalar_one()
        runs_succeeded = (
            await self.db.execute(
                select(func.count(PipelineRun.id)).where(
                    PipelineRun.status == RunStatus.SUCCESS
                )
            )
        ).scalar_one()
        runs_failed = (
            await self.db.execute(
                select(func.count(PipelineRun.id)).where(
                    PipelineRun.status == RunStatus.FAILED
                )
            )
        ).scalar_one()
        rows_processed = (
            await self.db.execute(
                select(func.coalesce(func.sum(PipelineRun.rows_processed), 0))
            )
        ).scalar_one()

        return DashboardStats(
            total_datasets=total_datasets,
            datasets_ready=datasets_ready,
            total_runs=total_runs,
            runs_succeeded=runs_succeeded,
            runs_failed=runs_failed,
            rows_processed_total=rows_processed,
            storage_bytes=storage_bytes,
        )

    async def runs_by_day(self, days: int = 14) -> list[RunsByDay]:
        day = func.date_trunc("day", PipelineRun.started_at).label("day")
        result = await self.db.execute(
            select(
                day,
                func.count(PipelineRun.id)
                .filter(PipelineRun.status == RunStatus.SUCCESS)
                .label("success"),
                func.count(PipelineRun.id)
                .filter(PipelineRun.status == RunStatus.FAILED)
                .label("failed"),
            )
            .where(PipelineRun.started_at >= func.now() - text(f"interval '{days} days'"))
            .group_by(day)
            .order_by(day)
        )
        return [
            RunsByDay(day=row.day.date(), success=row.success, failed=row.failed)
            for row in result.all()
        ]

    async def rows_by_day(self, days: int = 14) -> list[RowsByDay]:
        day = func.date_trunc("day", PipelineRun.started_at).label("day")
        result = await self.db.execute(
            select(day, func.coalesce(func.sum(PipelineRun.rows_processed), 0).label("rows"))
            .where(PipelineRun.started_at >= func.now() - text(f"interval '{days} days'"))
            .group_by(day)
            .order_by(day)
        )
        return [RowsByDay(day=row.day.date(), rows=row.rows) for row in result.all()]

    async def warehouse_summary(self) -> dict:
        """Read aggregates straight from the star schema (may be empty pre-ETL)."""
        try:
            fact_rows = (
                await self.db.execute(text("SELECT count(*) FROM warehouse.fact_sales"))
            ).scalar_one()
            order_stats = (
                await self.db.execute(
                    text(
                        "SELECT count(*) AS orders, "
                        "coalesce(round(avg(total_amount)::numeric, 2), 0) AS avg_order "
                        "FROM warehouse.fact_orders"
                    )
                )
            ).one()
            by_region = await self.db.execute(
                text(
                    """
                    SELECT r.region_name, round(sum(o.total_amount)::numeric, 2) AS revenue
                    FROM warehouse.fact_orders o
                    JOIN warehouse.dim_region r ON r.region_key = o.region_key
                    GROUP BY r.region_name
                    ORDER BY revenue DESC
                    """
                )
            )
            by_category = await self.db.execute(
                text(
                    """
                    SELECT p.category, round(sum(f.total_amount)::numeric, 2) AS revenue
                    FROM warehouse.fact_sales f
                    JOIN warehouse.dim_product p ON p.product_key = f.product_key
                    GROUP BY p.category
                    ORDER BY revenue DESC
                    LIMIT 8
                    """
                )
            )
            by_day = await self.db.execute(
                text(
                    """
                    SELECT d.full_date AS day, round(sum(f.total_amount)::numeric, 2) AS revenue
                    FROM warehouse.fact_sales f
                    JOIN warehouse.dim_date d ON d.date_key = f.date_key
                    GROUP BY d.full_date
                    ORDER BY d.full_date
                    """
                )
            )
            return {
                "fact_rows": fact_rows,
                "order_count": int(order_stats.orders),
                "avg_order_value": float(order_stats.avg_order),
                "revenue_by_category": [
                    {"category": r.category, "revenue": float(r.revenue)}
                    for r in by_category.all()
                ],
                "revenue_by_region": [
                    {"region": r.region_name, "revenue": float(r.revenue)}
                    for r in by_region.all()
                ],
                "revenue_by_day": [
                    {"day": r.day.isoformat(), "revenue": float(r.revenue)}
                    for r in by_day.all()
                ],
            }
        except Exception:
            # Warehouse tables not populated yet — return an empty summary.
            return {
                "fact_rows": 0,
                "order_count": 0,
                "avg_order_value": 0.0,
                "revenue_by_category": [],
                "revenue_by_region": [],
                "revenue_by_day": [],
            }
