import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import (
    get_audit_service,
    get_current_user,
    get_user_service,
    require_admin,
)
from app.models.user import User
from app.schemas.common import Page
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.audit import AuditService
from app.services.user import UserService

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_admin)])


@router.get("", response_model=Page[UserRead])
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: UserService = Depends(get_user_service),
) -> Page[UserRead]:
    items, total = await service.list(page, page_size)
    return Page(
        items=[UserRead.model_validate(u) for u in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    service: UserService = Depends(get_user_service),
    audit: AuditService = Depends(get_audit_service),
    acting_user: User = Depends(get_current_user),
) -> User:
    user = await service.create(payload)
    await audit.log(
        acting_user,
        "user.create",
        "user",
        str(user.id),
        {"email": user.email, "role": user.role.value},
    )
    return user


@router.get("/{user_id}", response_model=UserRead)
async def get_user(
    user_id: uuid.UUID, service: UserService = Depends(get_user_service)
) -> User:
    return await service.get(user_id)


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    service: UserService = Depends(get_user_service),
    audit: AuditService = Depends(get_audit_service),
    acting_user: User = Depends(get_current_user),
) -> User:
    user = await service.update(user_id, payload)
    await audit.log(
        acting_user,
        "user.update",
        "user",
        str(user.id),
        payload.model_dump(exclude_none=True, mode="json"),
    )
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    service: UserService = Depends(get_user_service),
    audit: AuditService = Depends(get_audit_service),
    acting_user: User = Depends(get_current_user),
) -> None:
    await service.delete(user_id, acting_user_id=acting_user.id)
    await audit.log(acting_user, "user.delete", "user", str(user_id))
