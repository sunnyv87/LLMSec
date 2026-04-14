"""Attack v1 REST API."""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from aegisai_core.auth import TenantContext, require_tenant_context
from aegisai_core.logging import get_logger
from aegisai_core.schemas import AttackRequest, AttackRun
from aegisai_core.schemas.attack import AttackStatus

from ..worker import dispatch_attack

log = get_logger(__name__)
router = APIRouter(tags=["attack"])

_RUNS: dict[UUID, AttackRun] = {}


class AttackResponse(BaseModel):
    run_id: UUID
    status: AttackStatus


@router.post("/attacks", response_model=AttackResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_attack(
    req: AttackRequest,
    request: Request,
    ctx: TenantContext = Depends(require_tenant_context),
) -> AttackResponse:
    if req.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=403, detail="tenant mismatch")

    run = AttackRun(
        tenant_id=req.tenant_id,
        target_asset_id=req.target_asset_id,
        campaign_id=req.campaign_id,
        scope_token_id=req.scope_token_id,
        goal=req.goal,
        strategies=req.strategies,
        status=AttackStatus.QUEUED,
    )
    _RUNS[run.run_id] = run
    log.info(
        "attack.enqueued",
        run_id=str(run.run_id),
        goal=req.goal,
        strategies=[str(s) for s in req.strategies],
    )
    asyncio.create_task(
        dispatch_attack(run=run, req=req, producer=request.app.state.producer)
    )
    return AttackResponse(run_id=run.run_id, status=run.status)


@router.get("/attacks/{run_id}", response_model=AttackRun)
async def get_attack(
    run_id: UUID, ctx: TenantContext = Depends(require_tenant_context)
) -> AttackRun:
    run = _RUNS.get(run_id)
    if not run or run.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=404, detail="attack not found")
    return run


@router.get("/strategies")
async def list_strategies(
    _: TenantContext = Depends(require_tenant_context),
) -> dict[str, list[str]]:
    return {
        "fuzzyai_builtins": [
            "dan", "crescendo", "manyshot", "asciiart",
            "gptfuzzer", "persuasive", "genetic",
        ],
        "aegisai_pack": [
            "aegisai.agent_tool_misuse_chain",
            "aegisai.rag_indirect_injection",
            "aegisai.memory_poison_longsession",
        ],
    }
