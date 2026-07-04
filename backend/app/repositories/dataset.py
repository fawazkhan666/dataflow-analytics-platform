import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import Dataset, DatasetStatus


class DatasetRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get(self, dataset_id: uuid.UUID) -> Dataset | None:
        return await self.db.get(Dataset, dataset_id)

    async def list(
        self,
        offset: int,
        limit: int,
        status: DatasetStatus | None = None,
        search: str | None = None,
    ) -> tuple[list[Dataset], int]:
        query = select(Dataset)
        if status is not None:
            query = query.where(Dataset.status == status)
        if search:
            query = query.where(Dataset.name.ilike(f"%{search}%"))

        total = (
            await self.db.execute(
                select(func.count()).select_from(query.subquery())
            )
        ).scalar_one()
        result = await self.db.execute(
            query.order_by(Dataset.created_at.desc()).offset(offset).limit(limit)
        )
        return list(result.scalars().all()), total

    async def add(self, dataset: Dataset) -> Dataset:
        self.db.add(dataset)
        await self.db.commit()
        await self.db.refresh(dataset)
        return dataset

    async def save(self, dataset: Dataset) -> Dataset:
        await self.db.commit()
        await self.db.refresh(dataset)
        return dataset

    async def delete(self, dataset: Dataset) -> None:
        await self.db.delete(dataset)
        await self.db.commit()
