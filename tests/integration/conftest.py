"""
tests/integration/conftest.py

WHY: Fixtures compartidos para tests de integración — TestClient async,
      base de datos de prueba, y datos semilla.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from src.core.database import TALLER_SCHEMA, Base, get_db
from src.main import create_app

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/test_app"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        # WHY: Base.metadata usa schema="taller" (ecosistema CCV, ver
        # src/core/database.py) — create_all no crea el schema en sí, solo
        # las tablas dentro de él, así que hay que provisionarlo primero
        # (mismo criterio que alembic/env.py contra la BD real).
        await conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {TALLER_SCHEMA}"))
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def test_client(
    test_session: AsyncSession,
) -> AsyncGenerator[AsyncClient, None]:
    app = create_app()

    async def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client
