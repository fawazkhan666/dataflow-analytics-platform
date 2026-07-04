"""Read side of the data-quality framework (reports are written by the ETL)."""
import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import Dataset
from app.models.quality_report import DataQualityReport
from app.schemas.quality import LineageEdge, LineageGraph, LineageNode
from app.services.exceptions import NotFoundError


class QualityService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def latest_report(self, dataset_id: uuid.UUID) -> DataQualityReport:
        result = await self.db.execute(
            select(DataQualityReport)
            .where(DataQualityReport.dataset_id == dataset_id)
            .order_by(DataQualityReport.created_at.desc())
            .limit(1)
        )
        report = result.scalar_one_or_none()
        if report is None:
            raise NotFoundError(
                "No quality report yet — the dataset has not been processed"
            )
        return report

    async def report_history(
        self, dataset_id: uuid.UUID, limit: int = 20
    ) -> list[DataQualityReport]:
        result = await self.db.execute(
            select(DataQualityReport)
            .where(DataQualityReport.dataset_id == dataset_id)
            .order_by(DataQualityReport.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def latest_scores(self) -> dict[str, int]:
        """dataset_id -> most recent quality score, for list views."""
        result = await self.db.execute(
            select(DataQualityReport.dataset_id, DataQualityReport.score).order_by(
                DataQualityReport.dataset_id, DataQualityReport.created_at.desc()
            )
        )
        scores: dict[str, int] = {}
        for dataset_id, score in result.all():
            scores.setdefault(str(dataset_id), score)
        return scores

    async def overview(self) -> list[dict]:
        """Latest quality report per dataset, joined with the dataset name —
        powers the platform-wide Data Quality page."""
        result = await self.db.execute(
            select(DataQualityReport, Dataset.name, Dataset.status)
            .join(Dataset, Dataset.id == DataQualityReport.dataset_id)
            .order_by(DataQualityReport.dataset_id, DataQualityReport.created_at.desc())
        )
        seen: set[str] = set()
        rows = []
        for report, dataset_name, dataset_status in result.all():
            key = str(report.dataset_id)
            if key in seen:
                continue
            seen.add(key)
            status = (
                "passed" if report.score >= 85
                else "warning" if report.score >= 60
                else "failed"
            )
            rows.append(
                {
                    "dataset_id": key,
                    "dataset_name": dataset_name,
                    "dataset_status": dataset_status.value
                    if hasattr(dataset_status, "value") else str(dataset_status),
                    "score": report.score,
                    "quality_status": status,
                    "total_rows": report.total_rows,
                    "duplicate_rows": report.duplicate_rows,
                    "rejected_rows": report.rejected_rows,
                    "empty_rows": report.empty_rows,
                    "checked_at": report.created_at.isoformat()
                    if report.created_at else None,
                }
            )
        rows.sort(key=lambda r: r["score"])
        return rows

    async def _fact_rows_for_dataset(self, dataset_id: uuid.UUID) -> int:
        try:
            result = await self.db.execute(
                text(
                    "SELECT count(*) FROM warehouse.fact_sales WHERE dataset_id = :ds"
                ).bindparams(ds=str(dataset_id))
            )
            return result.scalar_one()
        except Exception:
            # Warehouse schema absent (tests) or not yet populated.
            return 0

    async def lineage(self, dataset: Dataset) -> LineageGraph:
        """source file -> Spark job -> staged parquet + staging table -> star schema."""
        staging_table = f"staging.ds_{str(dataset.id).replace('-', '')}"
        nodes = [
            LineageNode(
                id="raw",
                label=f"{dataset.object_key} ({dataset.source_format.value.upper()})",
                kind="source",
            ),
            LineageNode(id="spark", label="PySpark clean · validate · cast", kind="job"),
            LineageNode(
                id="staged", label=f"staged parquet · datasets/{dataset.id}", kind="storage"
            ),
            LineageNode(id="staging", label=staging_table, kind="table"),
        ]
        edges = [
            LineageEdge(source="raw", target="spark"),
            LineageEdge(source="spark", target="staged"),
            LineageEdge(source="spark", target="staging"),
        ]

        if await self._fact_rows_for_dataset(dataset.id) > 0:
            nodes.append(
                LineageNode(
                    id="warehouse",
                    label=(
                        "warehouse.fact_sales + fact_orders + dim_date · "
                        "dim_product · dim_customer (SCD2) · dim_region"
                    ),
                    kind="warehouse",
                )
            )
            edges.append(LineageEdge(source="staging", target="warehouse"))
        return LineageGraph(nodes=nodes, edges=edges)
