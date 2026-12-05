import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from ..database import Base, get_async_session
from ..main import app
from ..config import settings


@pytest.fixture
async def db_session():
    assert (
        settings.test_database_url is not None
    ), "TEST_DATABASE_URL must be set in env"

    engine = create_async_engine(
        str(settings.test_database_url.get_secret_value()),
        pool_class=NullPool,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all())
        await conn.run_sync(Base.metadata.create_all())

    test_session_local = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    async with test_session_local as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all())

    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession):
    async def override_get_async_session():
        yield db_session

    app.dependency_overrides[get_async_session] = override_get_async_session

    async with AsyncClient(transport=ASGITransport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
