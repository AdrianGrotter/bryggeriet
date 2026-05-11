"""Shared pytest fixtures for the Bryggeriet API tests."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from bryggeriet_api.db import Base, get_session
from bryggeriet_api.main import app

TEST_DATABASE_URL = os.getenv("BRYGGERIET_TEST_DATABASE_URL")


@pytest_asyncio.fixture
async def _test_engine() -> AsyncIterator[AsyncEngine]:
    """Create the schema in the test database and drop it afterwards."""
    if not TEST_DATABASE_URL:
        pytest.skip("set BRYGGERIET_TEST_DATABASE_URL to run integration tests")

    engine = create_async_engine(TEST_DATABASE_URL, echo=False, pool_pre_ping=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield engine
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(_test_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Yield an :class:`AsyncSession` bound to the test engine."""
    session_maker = async_sessionmaker(
        bind=_test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_maker() as session:
        yield session


@pytest_asyncio.fixture
async def client(_test_engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    """Yield an :class:`AsyncClient` with ``get_session`` overridden to the test engine."""
    session_maker = async_sessionmaker(
        bind=_test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async def _override_get_session() -> AsyncIterator[AsyncSession]:
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_session] = _override_get_session
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
    finally:
        app.dependency_overrides.pop(get_session, None)
