"""FastAPI dependency wiring: DB sessions, services, and auth guards."""
import uuid

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User, UserRole
from app.repositories.dataset import DatasetRepository
from app.repositories.pipeline_run import PipelineRunRepository
from app.repositories.user import UserRepository
from app.services.airflow_client import AirflowClient
from app.services.audit import AuditService
from app.services.auth import AuthService
from app.services.dashboard import DashboardService
from app.services.dataset import DatasetService
from app.services.feature import FeatureService
from app.services.insights import InsightsService
from app.services.ml import MlService
from app.services.quality import QualityService
from app.services.storage import StorageService
from app.services.user import UserService
from app.services.warehouse import WarehouseService

bearer_scheme = HTTPBearer(auto_error=False)

_storage_service: StorageService | None = None


def get_storage() -> StorageService:
    global _storage_service
    if _storage_service is None:
        _storage_service = StorageService()
    return _storage_service


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db))


def get_user_service(db: AsyncSession = Depends(get_db)) -> UserService:
    return UserService(UserRepository(db))


def get_dataset_service(
    db: AsyncSession = Depends(get_db),
    storage: StorageService = Depends(get_storage),
) -> DatasetService:
    return DatasetService(DatasetRepository(db), storage)


def get_pipeline_run_repo(db: AsyncSession = Depends(get_db)) -> PipelineRunRepository:
    return PipelineRunRepository(db)


def get_dashboard_service(db: AsyncSession = Depends(get_db)) -> DashboardService:
    return DashboardService(db)


def get_audit_service(db: AsyncSession = Depends(get_db)) -> AuditService:
    return AuditService(db)


def get_quality_service(db: AsyncSession = Depends(get_db)) -> QualityService:
    return QualityService(db)


def get_feature_service(db: AsyncSession = Depends(get_db)) -> FeatureService:
    return FeatureService(db)


def get_ml_service(db: AsyncSession = Depends(get_db)) -> MlService:
    return MlService(db)


def get_warehouse_service(db: AsyncSession = Depends(get_db)) -> WarehouseService:
    return WarehouseService(db)


def get_insights_service(
    db: AsyncSession = Depends(get_db),
    storage: StorageService = Depends(get_storage),
) -> InsightsService:
    return InsightsService(db, storage)


def get_airflow_client() -> AirflowClient:
    return AirflowClient()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = await UserRepository(db).get(user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive"
        )
    return user


def require_role(*roles: UserRole):
    async def guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return guard


require_admin = require_role(UserRole.ADMIN)
require_any_role = require_role(UserRole.ADMIN, UserRole.ANALYST)
