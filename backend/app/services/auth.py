from app.core.security import create_access_token, verify_password
from app.models.user import User
from app.repositories.user import UserRepository
from app.services.exceptions import AuthenticationError


class AuthService:
    def __init__(self, users: UserRepository):
        self.users = users

    async def authenticate(self, email: str, password: str) -> tuple[User, str]:
        user = await self.users.get_by_email(email)
        if user is None or not verify_password(password, user.hashed_password):
            raise AuthenticationError("Invalid email or password")
        if not user.is_active:
            raise AuthenticationError("Account is deactivated")
        token = create_access_token(subject=str(user.id), role=user.role.value)
        return user, token
