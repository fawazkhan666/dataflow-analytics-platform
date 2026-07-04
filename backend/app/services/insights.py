"""Dataset insights service: loads a dataset's data and runs the profiling /
ML functions from `app.services.profiling` over it.

DataFrames are cached in-process keyed by (dataset_id, updated_at), so a user
clicking through the detail dashboard's tabs parses the file only once.
"""
import uuid
from collections import OrderedDict

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.dataset import Dataset
from app.models.quality_report import DataQualityReport
from app.services import profiling
from app.services.exceptions import NotFoundError, ValidationError
from app.services.storage import StorageService

logger = get_logger(__name__)

_CACHE_MAX_ENTRIES = 8
_df_cache: OrderedDict[str, pd.DataFrame] = OrderedDict()


class InsightsService:
    def __init__(self, db: AsyncSession, storage: StorageService):
        self.db = db
        self.storage = storage

    async def _get_dataset(self, dataset_id: uuid.UUID) -> Dataset:
        dataset = await self.db.get(Dataset, dataset_id)
        if dataset is None:
            raise NotFoundError("Dataset not found")
        return dataset

    def _load_df(self, dataset: Dataset) -> pd.DataFrame:
        cache_key = f"{dataset.id}:{dataset.updated_at}"
        if cache_key in _df_cache:
            _df_cache.move_to_end(cache_key)
            return _df_cache[cache_key]
        try:
            content = self.storage.get_raw(dataset.object_key)
        except Exception as exc:
            raise ValidationError(
                "The raw file for this dataset is unavailable in object storage"
            ) from exc
        df = profiling.load_dataframe(content, dataset.source_format.value)
        _df_cache[cache_key] = df
        if len(_df_cache) > _CACHE_MAX_ENTRIES:
            _df_cache.popitem(last=False)
        return df

    # ------------------------------------------------------------ endpoints

    async def profile(self, dataset_id: uuid.UUID) -> dict:
        dataset = await self._get_dataset(dataset_id)
        df = self._load_df(dataset)
        result = profiling.profile(df)
        result["dataset_id"] = str(dataset.id)
        result["name"] = dataset.name
        result["source_format"] = dataset.source_format.value
        result["source_type"] = dataset.source_type.value
        result["status"] = dataset.status.value
        result["last_ingested_at"] = dataset.updated_at.isoformat()
        result["summary"] = profiling.auto_summary(df)
        return result

    async def statistics(self, dataset_id: uuid.UUID) -> dict:
        dataset = await self._get_dataset(dataset_id)
        return profiling.column_statistics(self._load_df(dataset))

    async def preview(self, dataset_id: uuid.UUID, rows: int = 50) -> dict:
        dataset = await self._get_dataset(dataset_id)
        return profiling.preview(self._load_df(dataset), rows)

    async def anomalies(self, dataset_id: uuid.UUID, threshold: float = 3.0) -> dict:
        dataset = await self._get_dataset(dataset_id)
        return profiling.detect_anomalies(self._load_df(dataset), threshold)

    async def forecast(
        self,
        dataset_id: uuid.UUID,
        date_col: str | None,
        value_col: str | None,
        horizon: int,
    ) -> dict:
        dataset = await self._get_dataset(dataset_id)
        return profiling.forecast(self._load_df(dataset), date_col, value_col, horizon)

    async def ml_insights(self, dataset_id: uuid.UUID, target: str | None = None) -> dict:
        """Combined explainable-ML view: correlations, outliers, drift,
        recommendations, optional feature importance."""
        dataset = await self._get_dataset(dataset_id)
        df = self._load_df(dataset)

        importance = None
        if target:
            importance = profiling.feature_importance(df, target)

        return {
            "dataset_id": str(dataset.id),
            "summary": profiling.auto_summary(df),
            "correlation": profiling.correlation_matrix(df),
            "anomalies": profiling.detect_anomalies(df),
            "recommendations": profiling.recommendations(df),
            "feature_importance": importance,
            "drift": await self._drift(dataset),
        }

    async def _drift(self, dataset: Dataset) -> dict | None:
        """Schema/null drift between the two most recent ingestion runs."""
        result = await self.db.execute(
            select(DataQualityReport)
            .where(DataQualityReport.dataset_id == dataset.id)
            .order_by(DataQualityReport.created_at.desc())
            .limit(2)
        )
        reports = list(result.scalars().all())
        if len(reports) < 2:
            return None
        current, previous = reports[0], reports[1]
        return profiling.schema_drift(
            current.column_stats or [],
            previous.column_stats or [],
            current.total_rows,
            previous.total_rows,
        )
