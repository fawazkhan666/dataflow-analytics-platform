import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pipeline_run import PipelineRun, RunStatus


class PipelineRunRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get(self, run_id: uuid.UUID) -> PipelineRun | None:
        return await self.db.get(PipelineRun, run_id)

    async def list(
        self,
        offset: int,
        limit: int,
        status: RunStatus | None = None,
        dataset_id: uuid.UUID | None = None,
    ) -> tuple[list[PipelineRun], int]:
        query = select(PipelineRun)
        if status is not None:
            query = query.where(PipelineRun.status == status)
        if dataset_id is not None:
            query = query.where(PipelineRun.dataset_id == dataset_id)

        total = (
            await self.db.execute(select(func.count()).select_from(query.subquery()))
        ).scalar_one()
        result = await self.db.execute(
            query.order_by(PipelineRun.started_at.desc()).offset(offset).limit(limit)
        )
        return list(result.scalars().all()), total

    async def add(self, run: PipelineRun) -> PipelineRun:
        self.db.add(run)
        await self.db.commit()
        await self.db.refresh(run)
        return run
