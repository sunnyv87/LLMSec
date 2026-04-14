"""Tenant Service entrypoint."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from aegisai_core.config import settings
from aegisai_core.db import create_engine, dispose_engine, session_scope
from aegisai_core.errors import AegisError
from aegisai_core.logging import configure_logging, get_logger

log = get_logger(__name__)
app = FastAPI(title="AegisAI Tenant", version="2026.4.0")


@app.on_event("startup")
async def _startup() -> None:
    configure_logging("tenant")
    create_engine()


@app.on_event("shutdown")
async def _shutdown() -> None:
    await dispose_engine()


@app.exception_handler(AegisError)
async def aegis_error_handler(_request, exc: AegisError):
    return JSONResponse(
        status_code=exc.status,
        content={"code": exc.code, "message": str(exc)},
    )


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "tenant"}


class BootstrapRequest(BaseModel):
    slug: str
    name: str
    plan: str = "standard"
    region: str = "us-east-1"


class BootstrapResponse(BaseModel):
    tenant_id: UUID
    cell_id: str


@app.post("/v1/bootstrap", response_model=BootstrapResponse)
async def bootstrap(req: BootstrapRequest) -> BootstrapResponse:
    """Create a tenant directly in Postgres.

    Bypasses RLS (migrations role) because the tenant does not exist yet.
    """
    async with session_scope() as session:
        existing = (
            await session.execute(
                text("SELECT tenant_id FROM tenants WHERE slug = :s"), {"s": req.slug}
            )
        ).first()
        if existing:
            raise HTTPException(status_code=409, detail="slug already taken")
        tid = uuid4()
        await session.execute(
            text(
                """
                INSERT INTO tenants (tenant_id, slug, name, plan, region, cell_id)
                VALUES (:tid, :slug, :name, :plan, :region, :cell)
                """
            ),
            {
                "tid": str(tid),
                "slug": req.slug,
                "name": req.name,
                "plan": req.plan,
                "region": req.region,
                "cell": settings.cell_id,
            },
        )
    log.info("tenant.bootstrapped", tenant_id=str(tid), slug=req.slug)
    return BootstrapResponse(tenant_id=tid, cell_id=settings.cell_id)
