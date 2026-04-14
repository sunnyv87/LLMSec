"""HS256 JWT helpers for dev + internal service-to-service auth.

Production uses OIDC + SPIFFE; this is kept for local dev and internal tokens.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from uuid import UUID

import jwt as pyjwt

from ..config import settings
from ..errors import Unauthorized


@dataclass
class TokenClaims:
    sub: str  # user_id
    tid: str  # tenant_id
    roles: list[str]
    exp: int
    iss: str
    aud: str


def mint_token(
    *,
    user_id: UUID,
    tenant_id: UUID,
    roles: list[str] | None = None,
    ttl_seconds: int = 900,
) -> str:
    now = int(time.time())
    payload = {
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "sub": str(user_id),
        "tid": str(tenant_id),
        "roles": roles or [],
        "iat": now,
        "exp": now + ttl_seconds,
    }
    return pyjwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> TokenClaims:
    try:
        data = pyjwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
        )
    except pyjwt.PyJWTError as e:
        raise Unauthorized(f"invalid token: {e}") from e
    return TokenClaims(
        sub=data["sub"],
        tid=data["tid"],
        roles=list(data.get("roles", [])),
        exp=int(data["exp"]),
        iss=data["iss"],
        aud=data["aud"],
    )
