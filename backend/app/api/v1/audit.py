from fastapi import APIRouter, Depends, Query

from app.api.deps import get_audit_service, require_admin
from app.schemas.audit import AuditLogRead
from app.schemas.common import Page
from app.services.audit import AuditService

router = APIRouter(prefix="/audit", tags=["audit"], dependencies=[Depends(require_admin)])


@router.get("", response_model=Page[AuditLogRead])
async def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    action: str | None = Query(None, max_length=128),
    user_email: str | None = Query(None, max_length=255),
    audit: AuditService = Depends(get_audit_service),
) -> Page[AuditLogRead]:
    items, total = await audit.list(
        offset=(page - 1) * page_size,
        limit=page_size,
        action=action,
        user_email=user_email,
    )
    return Page(
        items=[AuditLogRead.model_validate(a) for a in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/actions", response_model=list[str])
async def list_actions(audit: AuditService = Depends(get_audit_service)) -> list[str]:
    return await audit.distinct_actions()
