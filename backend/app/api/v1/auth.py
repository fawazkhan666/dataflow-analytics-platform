from fastapi import APIRouter, Depends

from app.api.deps import get_audit_service, get_auth_service, get_current_user
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserRead
from app.services.audit import AuditService
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    auth: AuthService = Depends(get_auth_service),
    audit: AuditService = Depends(get_audit_service),
) -> TokenResponse:
    user, token = await auth.authenticate(payload.email, payload.password)
    await audit.log(user, "auth.login", "user", str(user.id))
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserRead)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
