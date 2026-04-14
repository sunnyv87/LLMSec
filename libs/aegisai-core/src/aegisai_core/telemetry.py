"""Thin OpenTelemetry bootstrap + tenant-scoped context helpers.

The real OTel exporter is wired up via env vars by the platform team in prod.
Locally we noop so services start without an OTel collector.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator
from uuid import UUID

import structlog

_tenant_id_var: ContextVar[UUID | None] = ContextVar("aegis_tenant_id", default=None)
_request_id_var: ContextVar[str | None] = ContextVar("aegis_request_id", default=None)


def current_tenant_id() -> UUID | None:
    return _tenant_id_var.get()


def current_request_id() -> str | None:
    return _request_id_var.get()


@contextmanager
def tenant_context(tenant_id: UUID, request_id: str | None = None) -> Iterator[None]:
    """Bind tenant + request IDs to log + OTel context for the duration of a block."""
    t_tok = _tenant_id_var.set(tenant_id)
    r_tok = _request_id_var.set(request_id) if request_id else None
    structlog.contextvars.bind_contextvars(
        tenant_id=str(tenant_id),
        request_id=request_id or "",
    )
    try:
        yield
    finally:
        _tenant_id_var.reset(t_tok)
        if r_tok:
            _request_id_var.reset(r_tok)
        structlog.contextvars.unbind_contextvars("tenant_id", "request_id")
