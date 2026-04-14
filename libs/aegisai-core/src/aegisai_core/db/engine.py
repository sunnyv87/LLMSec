"""Async SQLAlchemy engine + tenant-aware session helpers.

Every request handler must enter a ``tenant_session(tenant_id)`` block before
touching Postgres. That block:

  1. Switches the session role to ``aegis_app`` (a non-``BYPASSRLS`` role).
  2. Sets ``app.tenant_id`` on the session so RLS policies pin all queries
     to the caller's tenant.

Callers that forget to enter a tenant session hit RLS policies that return
zero rows — making leakage impossible even in the presence of bugs.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from ..config import settings

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def create_engine(url: str | None = None) -> AsyncEngine:
    global _engine, _sessionmaker
    if _engine is not None:
        return _engine
    _engine = create_async_engine(
        url or settings.db_url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        future=True,
    )
    _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_engine() -> AsyncEngine:
    return _engine or create_engine()


def _smk() -> async_sessionmaker[AsyncSession]:
    if _sessionmaker is None:
        create_engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _sessionmaker = None


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """Plain session scope — no tenant isolation. Reserved for migrations + platform code."""
    async with _smk()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def tenant_session(tenant_id: UUID) -> AsyncIterator[AsyncSession]:
    """Session scoped to a tenant with RLS enforcement."""
    async with _smk()() as session:
        # Assume the app role for this connection so it does NOT bypass RLS.
        await session.execute(text(f"SET LOCAL ROLE {settings.db_app_role}"))
        await session.execute(
            text("SET LOCAL app.tenant_id = :tid"), {"tid": str(tenant_id)}
        )
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Backwards-compat name used by services.
get_session = tenant_session
