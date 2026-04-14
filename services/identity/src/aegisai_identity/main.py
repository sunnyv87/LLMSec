"""Identity Service entrypoint."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from aegisai_core.auth import TenantContext, mint_token, require_tenant_context
from aegisai_core.errors import AegisError
from aegisai_core.logging import configure_logging, get_logger

log = get_logger(__name__)
app = FastAPI(title="AegisAI Identity", version="2026.4.0")


@app.on_event("startup")
async def _startup() -> None:
    configure_logging("identity")


@app.exception_handler(AegisError)
async def aegis_error_handler(_request, exc: AegisError):
    return JSONResponse(
        status_code=exc.status,
        content={"code": exc.code, "message": str(exc)},
    )


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "identity"}


class TokenRequest(BaseModel):
    tenant_id: UUID
    user_id: UUID | None = None
    roles: list[str] = []


class TokenResponse(BaseModel):
    token: str


@app.post("/v1/token", response_model=TokenResponse)
async def issue_token(req: TokenRequest) -> TokenResponse:
    user_id = req.user_id or uuid4()
    token = mint_token(user_id=user_id, tenant_id=req.tenant_id, roles=req.roles)
    log.info("identity.token.minted", user_id=str(user_id), tenant_id=str(req.tenant_id))
    return TokenResponse(token=token)


@app.get("/v1/me")
async def me(ctx: TenantContext = Depends(require_tenant_context)) -> dict:
    return {
        "user_id": str(ctx.user_id),
        "tenant_id": str(ctx.tenant_id),
        "roles": ctx.roles,
    }
