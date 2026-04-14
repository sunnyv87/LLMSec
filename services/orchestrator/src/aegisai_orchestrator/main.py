"""FastAPI entrypoint for the Red Team Orchestrator."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from temporalio.client import Client

from aegisai_core.config import settings
from aegisai_core.errors import AegisError
from aegisai_core.logging import configure_logging, get_logger

from .api.v1 import router as v1_router

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging("orchestrator")
    try:
        client = await Client.connect(settings.temporal_host, namespace=settings.temporal_namespace)
        app.state.temporal = client
        log.info("orchestrator.temporal.connected", host=settings.temporal_host)
    except Exception as e:
        log.warning("orchestrator.temporal.unavailable", err=str(e))
        app.state.temporal = None
    yield


app = FastAPI(
    title="AegisAI Red Team Orchestrator",
    version="2026.4.0",
    lifespan=lifespan,
)
app.include_router(v1_router, prefix="/v1")


@app.exception_handler(AegisError)
async def aegis_error_handler(_request, exc: AegisError):
    return JSONResponse(
        status_code=exc.status,
        content={"code": exc.code, "message": str(exc), "details": exc.details},
    )


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "orchestrator"}
