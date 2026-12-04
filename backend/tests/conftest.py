
import pytest_asyncio

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession
)

from httpx import ASGITransport, AsyncClient

from app.main import app
from app.core.config import settings
from app.database.base import Base
from app.database.session import get_db

# Register all database models without shadowing the FastAPI `app` instance.
from app import models as _models  # noqa: F401


TEST_DATABASE_URL = settings.TEST_DATABASE_URL

if not TEST_DATABASE_URL:
    raise RuntimeError(
        "TEST_DATABASE_URL is missing from .env"
    )

# Safety guard: never allow tests to reset development data.
from sqlalchemy.engine import make_url

database_name = make_url(TEST_DATABASE_URL).database

if database_name != "smartserve_test_db":
    raise RuntimeError(
        "Tests can only run against smartserve_test_db. "
        f"Current database: {database_name}"
    )


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False
    )

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine):
    TestSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    async with TestSessionLocal() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()
