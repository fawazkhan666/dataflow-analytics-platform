"""Test fixtures: in-memory SQLite DB, fake object storage, seeded users."""
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.deps import get_storage
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole

ADMIN_EMAIL = "admin@test.local"
ANALYST_EMAIL = "analyst@test.local"
PASSWORD = "testpassword1!"


class FakeStorage:
    """In-memory stand-in for the MinIO-backed StorageService."""

    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.bucket_raw = "test-raw"
        self.bucket_staged = "test-staged"

    def ensure_buckets(self):
        pass

    def upload_raw(self, object_key, data, content_type):
        self.objects[object_key] = data

    def get_raw(self, object_key):
        if object_key not in self.objects:
            raise KeyError(object_key)
        return self.objects[object_key]

    def delete_raw(self, object_key):
        self.objects.pop(object_key, None)

    def presigned_download_url(self, object_key):
        return f"http://fake-storage/{object_key}"

    def total_raw_bytes(self):
        return sum(len(v) for v in self.objects.values())


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session_factory(db_engine):
    return async_sessionmaker(bind=db_engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def seeded_users(db_session_factory):
    async with db_session_factory() as session:
        users = [
            User(
                email=ADMIN_EMAIL,
                full_name="Test Admin",
                hashed_password=hash_password(PASSWORD),
                role=UserRole.ADMIN,
            ),
            User(
                email=ANALYST_EMAIL,
                full_name="Test Analyst",
                hashed_password=hash_password(PASSWORD),
                role=UserRole.ANALYST,
            ),
        ]
        session.add_all(users)
        await session.commit()
    return users


@pytest_asyncio.fixture
async def fake_storage():
    return FakeStorage()


@pytest_asyncio.fixture
async def client(db_session_factory, fake_storage, seeded_users):
    async def override_get_db():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_storage] = lambda: fake_storage

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


async def login(client: AsyncClient, email: str) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest_asyncio.fixture
async def admin_headers(client):
    return await login(client, ADMIN_EMAIL)


@pytest_asyncio.fixture
async def analyst_headers(client):
    return await login(client, ANALYST_EMAIL)
