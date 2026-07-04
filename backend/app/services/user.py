import uuid

from app.core.security import hash_password
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate, UserUpdate
from app.services.exceptions import ConflictError, NotFoundError, ValidationError


class UserService:
    def __init__(self, users: UserRepository):
        self.users = users

    async def create(self, payload: UserCreate) -> User:
        if await self.users.get_by_email(payload.email) is not None:
            raise ConflictError(f"A user with email {payload.email} already exists")
        user = User(
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role=payload.role,
        )
        return await self.users.add(user)

    async def get(self, user_id: uuid.UUID) -> User:
        user = await self.users.get(user_id)
        if user is None:
            raise NotFoundError("User not found")
        return user

    async def list(self, page: int, page_size: int) -> tuple[list[User], int]:
        return await self.users.list(offset=(page - 1) * page_size, limit=page_size)

    async def update(self, user_id: uuid.UUID, payload: UserUpdate) -> User:
        user = await self.get(user_id)
        if payload.full_name is not None:
            user.full_name = payload.full_name
        if payload.role is not None:
            user.role = payload.role
        if payload.is_active is not None:
            user.is_active = payload.is_active
        return await self.users.save(user)

    async def delete(self, user_id: uuid.UUID, acting_user_id: uuid.UUID) -> None:
        if user_id == acting_user_id:
            raise ValidationError("You cannot delete your own account")
        user = await self.get(user_id)
        await self.users.delete(user)
