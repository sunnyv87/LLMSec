"""Risk Scoring Service entrypoint.

Exposes a synchronous ``POST /v1/score`` endpoint for ad-hoc scoring and runs
a background Kafka consumer that scores every normalized finding on the way
to the Finding Store.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from aegisai_core.bus import Kafka, Topics
from aegisai_core.errors import AegisError
from aegisai_core.logging import configure_logging, get_logger
from aegisai_core.schemas import UnifiedFinding

from .context import RiskContext
from .scorer import score_finding

log = get_logger(__name__)


async def consume_and_score(producer, stop_event: asyncio.Event):
    from uuid import UUID

    # Dev-mode single-tenant topic; production subscribes dynamically from
    # the Tenant Service catalog (same pattern as the Normalizer).
    _DEV_TENANT_ID = UUID("11111111-1111-1111-1111-111111111111")
    consumer = Kafka.consumer(
        [Topics.finding_normalized(_DEV_TENANT_ID)], group_id="aegisai-risk"
    )
    await consumer.start()
    try:
        async for msg in consumer:
            if stop_event.is_set():
                break
            evt = msg["value"]
            try:
                f = UnifiedFinding.model_validate(evt)
            except Exception as e:
                log.warning("risk.bad_payload", err=str(e))
                continue
            # In prod RiskContext is hydrated from Asset Registry by asset_id.
            ctx = RiskContext.default()
            result = score_finding(f, ctx)
            f.risk_score = result.score
            f.risk_band = result.band
            f.risk_explanation = result.explanation
            await producer.send(
                Topics.finding_scored(f.tenant_id),
                f.model_dump(mode="json"),
                key=f.dedupe_key,
            )
            log.info(
                "risk.scored",
                vuln=f.vulnerability_type,
                score=result.score,
                band=str(result.band),
            )
    finally:
        await consumer.stop()


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging("risk")
    producer = Kafka.producer()
    await producer.start()
    app.state.producer = producer
    stop = asyncio.Event()
    app.state.stop = stop
    app.state.consumer_task = asyncio.create_task(consume_and_score(producer, stop))
    log.info("risk.startup")
    try:
        yield
    finally:
        stop.set()
        await producer.stop()
        try:
            await asyncio.wait_for(app.state.consumer_task, timeout=5)
        except Exception:
            pass
        log.info("risk.shutdown")


app = FastAPI(title="AegisAI Risk Scoring", version="2026.4.0", lifespan=lifespan)


@app.exception_handler(AegisError)
async def aegis_error_handler(_request, exc: AegisError):
    return JSONResponse(
        status_code=exc.status,
        content={"code": exc.code, "message": str(exc), "details": exc.details},
    )


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "risk"}


@app.post("/v1/score")
async def score_endpoint(finding: UnifiedFinding) -> dict:
    result = score_finding(finding, RiskContext.default())
    return {
        "score": result.score,
        "band": result.band,
        "explanation": result.explanation.model_dump(),
    }
