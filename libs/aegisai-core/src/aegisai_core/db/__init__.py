"""AegisAI database layer.

Wraps SQLAlchemy 2.x async with a tenant-scoped session helper that sets
``app.tenant_id`` on every connection so Postgres Row-Level Security policies
can isolate tenants.
"""

from __future__ import annotations

from .engine import (
    create_engine,
    dispose_engine,
    get_engine,
    get_session,
    session_scope,
    tenant_session,
)

__all__ = [
    "create_engine",
    "dispose_engine",
    "get_engine",
    "get_session",
    "session_scope",
    "tenant_session",
]
