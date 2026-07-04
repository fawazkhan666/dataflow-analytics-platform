import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_audit_service, get_feature_service, require_any_role
from app.models.user import User
from app.schemas.common import Page
from app.schemas.feature import FeatureCreate, FeatureRead
from app.services.audit import AuditService
from app.services.feature import FeatureService

router = APIRouter(prefix="/features", tags=["features"])


@router.get("", response_model=Page[FeatureRead])
async def list_features(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    entity: str | None = Query(None, max_length=128),
    service: FeatureService = Depends(get_feature_service),
    _: User = Depends(require_any_role),
) -> Page[FeatureRead]:
    items, total = await service.list(
        offset=(page - 1) * page_size, limit=page_size, entity=entity
    )
    return Page(
        items=[FeatureRead.model_validate(f) for f in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=FeatureRead, status_code=status.HTTP_201_CREATED)
async def create_feature(
    payload: FeatureCreate,
    service: FeatureService = Depends(get_feature_service),
    audit: AuditService = Depends(get_audit_service),
    user: User = Depends(require_any_role),
) -> FeatureRead:
    feature = await service.create(payload, owner=user)
    await audit.log(
        user, "feature.create", "feature", str(feature.id), {"name": feature.name}
    )
    return FeatureRead.model_validate(feature)


@router.delete("/{feature_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_feature(
    feature_id: uuid.UUID,
    service: FeatureService = Depends(get_feature_service),
    audit: AuditService = Depends(get_audit_service),
    user: User = Depends(require_any_role),
) -> None:
    feature = await service.delete(feature_id)
    await audit.log(
        user, "feature.delete", "feature", str(feature_id), {"name": feature.name}
    )
