"""Finding Store v1 REST API."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from aegisai_core.auth import TenantContext, require_tenant_context
from aegisai_core.schemas import UnifiedFinding
from aegisai_core.schemas.common import Severity, Status

from ..repository import get_finding, list_findings, patch_finding, upsert_finding

router = APIRouter(tags=["findings"])


class FindingList(BaseModel):
    items: list[dict]
    count: int


@router.get("/findings", response_model=FindingList)
async def list_(
    ctx: TenantContext = Depends(require_tenant_context),
    status: Status | None = None,
    severity: Severity | None = None,
    engine: str | None = None,
    asset_id: UUID | None = None,
    limit: int = 100,
) -> FindingList:
    items = await list_findings(
        tenant_id=ctx.tenant_id,
        status=status,
        severity=severity,
        engine=engine,
        asset_id=asset_id,
        limit=limit,
    )
    return FindingList(items=items, count=len(items))


@router.get("/findings/{finding_id}")
async def get_(finding_id: UUID, ctx: TenantContext = Depends(require_tenant_context)) -> dict:
    r = await get_finding(ctx.tenant_id, finding_id)
    if r is None:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.post("/findings", status_code=201)
async def create_(
    finding: UnifiedFinding, ctx: TenantContext = Depends(require_tenant_context)
) -> dict:
    if finding.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=403, detail="tenant mismatch")
    await upsert_finding(finding)
    return (await get_finding(ctx.tenant_id, finding.finding_id)) or {}


class Patch(BaseModel):
    status: Status | None = None
    assignee: UUID | None = None


@router.patch("/findings/{finding_id}")
async def patch_(
    finding_id: UUID,
    patch: Patch,
    ctx: TenantContext = Depends(require_tenant_context),
) -> dict:
    r = await patch_finding(ctx.tenant_id, finding_id, status=patch.status, assignee=patch.assignee)
    if r is None:
        raise HTTPException(status_code=404, detail="not found")
    return r
