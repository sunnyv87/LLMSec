"""Request-scoped tenant context + FastAPI dependencies.

Every inbound request is expected to present a bearer JWT. The dependency
decodes it, resolves the tenant, stamps the context variables used by logging
and the DB session helpers, and hands a ``TenantContext`` to the route handler.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from fastapi import Header, HTTPException, status

from ..errors import Unauthorized
from ..telemetry import tenant_context as bind_tenant_ctx
from .jwt import TokenClaims, decode_token


@dataclass
class TenantContext:
    tenant_id: UUID
    user_id: UUID
    roles: list[str]
    claims: TokenClaims


def _parse_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing bearer")
    return authorization.split(" ", 1)[1].strip()


async def require_bearer(authorization: str | None = Header(default=None)) -> TokenClaims:
    token = _parse_bearer(authorization)
    try:
        return decode_token(token)
    except Unauthorized as e:
        raise HTTPException(status_code=401, detail=str(e)) from e


async def require_tenant_context(
    authorization: str | None = Header(default=None),
) -> TenantContext:
    claims = await require_bearer(authorization)
    ctx = TenantContext(
        tenant_id=UUID(claims.tid),
        user_id=UUID(claims.sub),
        roles=claims.roles,
        claims=claims,
    )
    # Keep log/tracing context consistent across the request lifetime.
    bind_tenant_ctx(ctx.tenant_id).__enter__()  # noqa: SLF001 — request-scoped
    return ctx
