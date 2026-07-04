import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feature import FeatureDefinition
from app.models.user import User
from app.schemas.feature import FeatureCreate
from app.services.exceptions import ConflictError, NotFoundError


class FeatureService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, payload: FeatureCreate, owner: User) -> FeatureDefinition:
        existing = await self.db.execute(
            select(FeatureDefinition).where(FeatureDefinition.name == payload.name)
        )
        if existing.scalar_one_or_none() is not None:
            raise ConflictError(f"Feature '{payload.name}' already exists")

        feature = FeatureDefinition(
            name=payload.name,
            description=payload.description,
            entity=payload.entity,
            dtype=payload.dtype,
            expression=payload.expression,
            owner_email=owner.email,
        )
        self.db.add(feature)
        await self.db.commit()
        await self.db.refresh(feature)
        return feature

    async def list(
        self, offset: int, limit: int, entity: str | None = None
    ) -> tuple[list[FeatureDefinition], int]:
        query = select(FeatureDefinition)
        if entity:
            query = query.where(FeatureDefinition.entity == entity)
        total = (
            await self.db.execute(select(func.count()).select_from(query.subquery()))
        ).scalar_one()
        result = await self.db.execute(
            query.order_by(FeatureDefinition.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all()), total

    async def delete(self, feature_id: uuid.UUID) -> FeatureDefinition:
        feature = await self.db.get(FeatureDefinition, feature_id)
        if feature is None:
            raise NotFoundError("Feature not found")
        await self.db.delete(feature)
        await self.db.commit()
        return feature
