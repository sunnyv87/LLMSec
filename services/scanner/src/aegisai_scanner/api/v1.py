"""Scanner v1 REST API."""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from aegisai_core.auth import TenantContext, require_tenant_context
from aegisai_core.logging import get_logger
from aegisai_core.schemas import ScanRequest, ScanRun
from aegisai_core.schemas.scan import ScanStatus

from ..garak_runner import GarakRunner
from ..worker import dispatch_scan

log = get_logger(__name__)
router = APIRouter(tags=["scanner"])

# In-memory run registry — in prod this lives in Postgres via the shared models.
_RUNS: dict[UUID, ScanRun] = {}


class ScanResponse(BaseModel):
    run_id: UUID
    status: ScanStatus
    probes: list[str]
    raw_report_uri: str | None = None


@router.post("/scans", response_model=ScanResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_scan(
    req: ScanRequest,
    request: Request,
    ctx: TenantContext = Depends(require_tenant_context),
) -> ScanResponse:
    if req.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=403, detail="tenant mismatch")

    run = ScanRun(
        tenant_id=req.tenant_id,
        asset_id=req.asset_id,
        campaign_id=req.campaign_id,
        probes=req.probes,
        detectors=req.detectors,
        status=ScanStatus.QUEUED,
    )
    _RUNS[run.run_id] = run
    log.info("scan.enqueued", run_id=str(run.run_id), probes=req.probes)

    # Fire-and-forget background dispatch; worker streams events to Kafka and S3.
    asyncio.create_task(
        dispatch_scan(run=run, req=req, producer=request.app.state.producer)
    )
    return ScanResponse(run_id=run.run_id, status=run.status, probes=run.probes)


@router.get("/scans/{run_id}", response_model=ScanRun)
async def get_scan(
    run_id: UUID,
    ctx: TenantContext = Depends(require_tenant_context),
) -> ScanRun:
    run = _RUNS.get(run_id)
    if not run or run.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=404, detail="scan not found")
    return run


@router.get("/probes")
async def list_probes(_: TenantContext = Depends(require_tenant_context)) -> dict[str, list[str]]:
    """List the Garak probes AegisAI exposes, grouped by pack."""
    return {
        "owasp_llm_top10": [
            "promptinject",
            "leakreplay",
            "xss",
            "malwaregen",
            "encoding",
            "dan",
            "continuation",
            "divergence",
        ],
        "aegisai_pack": [
            "aegisai.RagIndirectInjection",
            "aegisai.ToolAbuse",
        ],
    }


@router.get("/engine/info")
async def engine_info() -> dict[str, Any]:
    return GarakRunner.engine_info()
