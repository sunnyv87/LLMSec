"""FastAPI entrypoint for the Scanner (Garak wrapper) service."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from aegisai_core.bus import Kafka
from aegisai_core.db import create_engine, dispose_engine
from aegisai_core.errors import AegisError
from aegisai_core.logging import configure_logging, get_logger

from .api.v1 import router as v1_router

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging("scanner")
    create_engine()
    producer = Kafka.producer()
    await producer.start()
    app.state.producer = producer
    log.info("scanner.startup")
    try:
        yield
    finally:
        await producer.stop()
        await dispose_engine()
        log.info("scanner.shutdown")


app = FastAPI(
    title="AegisAI Scanner (Garak wrapper)",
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
    return {"status": "ok", "service": "scanner", "engine": "garak"}
