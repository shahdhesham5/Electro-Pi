"""Pytest fixtures: testcontainers Postgres, async DB session, test client."""
import asyncio
from collections.abc import AsyncGenerator, Generator
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text

from app.database import Base, get_db
from app.main import app
from app.models import Item, Membership, Organization, Role, User
from app.core.security import hash_password, create_access_token

try:
    from testcontainers.postgres import PostgresContainer
    HAS_DOCKER = True
except Exception:
    HAS_DOCKER = False


def _docker_unavailable():
    try:
        import docker
        docker.from_env().ping()
        return False
    except Exception:
        return True


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def pg_container() -> Generator:
    if not HAS_DOCKER or _docker_unavailable():
        pytest.skip("Docker not available; start Docker to run integration tests")
    with PostgresContainer("postgres:16-alpine") as postgres:
        yield postgres


@pytest.fixture(scope="session")
def db_url(pg_container: PostgresContainer) -> str:
    host = pg_container.get_container_host_ip()
    port = pg_container.get_exposed_port(5432)
    return f"postgresql+asyncpg://postgres:postgres@{host}:{port}/test"


@pytest_asyncio.fixture(scope="session")
async def engine(db_url: str):
    eng = create_async_engine(db_url, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_users_fts
            ON users USING GIN (to_tsvector('english', coalesce(full_name,'') || ' ' || coalesce(email,'')))
        """))
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db_session(engine) -> AsyncGenerator[AsyncSession, None]:
    async_session = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False
    )
    async with async_session() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession, db_url: str):
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        email="admin@example.com",
        hashed_password=hash_password("StrongPassword123"),
        full_name="Admin User",
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest_asyncio.fixture
async def test_org(db_session: AsyncSession, test_user: User) -> Organization:
    org = Organization(org_name="Test Org")
    db_session.add(org)
    await db_session.flush()
    db_session.add(
        Membership(user_id=test_user.id, organization_id=org.id, role=Role.admin)
    )
    await db_session.flush()
    return org


@pytest_asyncio.fixture
async def auth_headers(test_user: User) -> dict[str, str]:
    token = create_access_token(test_user.id)
    return {"Authorization": f"Bearer {token}"}
