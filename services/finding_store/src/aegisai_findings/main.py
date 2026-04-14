"""Finding Store service entrypoint."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from aegisai_core.db import create_engine, dispose_engine
from aegisai_core.errors import AegisError
from aegisai_core.logging import configure_logging, get_logger

from .api.v1 import router as v1_router
from .consumer import run_consumer

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging("findings")
    create_engine()
    stop_event = asyncio.Event()
    app.state.stop = stop_event
    app.state.consumer_task = asyncio.create_task(run_consumer(stop_event))
    log.info("findings.startup")
    try:
        yield
    finally:
        stop_event.set()
        try:
            await asyncio.wait_for(app.state.consumer_task, timeout=5)
        except Exception:
            pass
        await dispose_engine()
        log.info("findings.shutdown")


app = FastAPI(title="AegisAI Finding Store", version="2026.4.0", lifespan=lifespan)
app.include_router(v1_router, prefix="/v1")


@app.exception_handler(AegisError)
async def aegis_error_handler(_request, exc: AegisError):
    return JSONResponse(
        status_code=exc.status,
        content={"code": exc.code, "message": str(exc), "details": exc.details},
    )


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "findings"}
