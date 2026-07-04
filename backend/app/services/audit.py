"""Audit trail: every sensitive user action is recorded to audit_logs."""
from __future__ import annotations  # `list[str]` inside the class shadows .list()

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.audit_log import AuditLog
from app.models.user import User

logger = get_logger(__name__)


class AuditService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def log(
        self,
        actor: User,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        detail: dict | None = None,
    ) -> None:
        entry = AuditLog(
            user_id=actor.id,
            user_email=actor.email,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
        )
        self.db.add(entry)
        await self.db.commit()
        logger.info(
            "audit", action=action, actor=actor.email, resource=resource_id
        )

    async def list(
        self,
        offset: int,
        limit: int,
        action: str | None = None,
        user_email: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        query = select(AuditLog)
        if action:
            query = query.where(AuditLog.action == action)
        if user_email:
            query = query.where(AuditLog.user_email.ilike(f"%{user_email}%"))

        total = (
            await self.db.execute(select(func.count()).select_from(query.subquery()))
        ).scalar_one()
        result = await self.db.execute(
            query.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit)
        )
        return list(result.scalars().all()), total

    async def distinct_actions(self) -> list[str]:
        result = await self.db.execute(
            select(AuditLog.action).distinct().order_by(AuditLog.action)
        )
        return list(result.scalars().all())


def make_log_id(value: uuid.UUID | str | None) -> str | None:
    return str(value) if value is not None else None
