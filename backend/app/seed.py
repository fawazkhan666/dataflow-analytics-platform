"""Seed initial users on first startup (dev convenience, gated by SEED_DEMO_USERS)."""
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models.user import User, UserRole
from app.repositories.user import UserRepository

logger = get_logger(__name__)


async def seed_initial_users() -> None:
    settings = get_settings()
    async with AsyncSessionLocal() as db:
        repo = UserRepository(db)
        for email, password, name, role in (
            (settings.admin_email, settings.admin_password, "Platform Admin", UserRole.ADMIN),
            (settings.analyst_email, settings.analyst_password, "Data Analyst", UserRole.ANALYST),
        ):
            if await repo.get_by_email(email) is None:
                await repo.add(
                    User(
                        email=email,
                        full_name=name,
                        hashed_password=hash_password(password),
                        role=role,
                    )
                )
                logger.info("user_seeded", email=email, role=role.value)
