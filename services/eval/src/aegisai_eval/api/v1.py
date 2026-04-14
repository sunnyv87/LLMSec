"""Eval v1 REST API."""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from aegisai_core.auth import TenantContext, require_tenant_context
from aegisai_core.logging import get_logger
from aegisai_core.schemas import EvalRequest, EvalRun
from aegisai_core.schemas.eval import EvalStatus

from ..worker import dispatch_eval

log = get_logger(__name__)
router = APIRouter(tags=["eval"])

_RUNS: dict[UUID, EvalRun] = {}


class EvalResponse(BaseModel):
    run_id: UUID
    status: EvalStatus


@router.post("/evals", response_model=EvalResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_eval(
    req: EvalRequest,
    request: Request,
    ctx: TenantContext = Depends(require_tenant_context),
) -> EvalResponse:
    if req.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=403, detail="tenant mismatch")

    run = EvalRun(
        tenant_id=req.tenant_id,
        suite_id=req.suite_id,
        campaign_id=req.campaign_id,
        source=req.source,
        status=EvalStatus.QUEUED,
    )
    _RUNS[run.run_id] = run
    log.info("eval.enqueued", run_id=str(run.run_id), suite_id=str(req.suite_id))
    asyncio.create_task(
        dispatch_eval(run=run, req=req, producer=request.app.state.producer)
    )
    return EvalResponse(run_id=run.run_id, status=run.status)


@router.get("/evals/{run_id}", response_model=EvalRun)
async def get_eval(
    run_id: UUID, ctx: TenantContext = Depends(require_tenant_context)
) -> EvalRun:
    run = _RUNS.get(run_id)
    if not run or run.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=404, detail="eval not found")
    return run
