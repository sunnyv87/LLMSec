"""Orchestrator v1 REST API — launches red-team campaigns."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from aegisai_core.auth import TenantContext, require_tenant_context
from aegisai_core.config import settings
from aegisai_core.logging import get_logger
from aegisai_core.schemas import CampaignRequest, CampaignResult

from ..workflows.redteam_campaign import RedTeamCampaign

log = get_logger(__name__)
router = APIRouter(tags=["orchestrator"])


class CampaignAccepted(BaseModel):
    campaign_id: UUID
    workflow_id: str
    status: str = "queued"


@router.post(
    "/campaigns",
    response_model=CampaignAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_campaign(
    req: CampaignRequest,
    request: Request,
    ctx: TenantContext = Depends(require_tenant_context),
) -> CampaignAccepted:
    if req.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=403, detail="tenant mismatch")

    campaign_id = uuid4()
    workflow_id = f"redteam-{req.tenant_id}-{campaign_id}"
    client = request.app.state.temporal

    if client is None:
        # Temporal unavailable — run the workflow inline in dev so the full
        # pipeline can still be exercised via the HTTP API.
        log.warning("orchestrator.temporal.inline_fallback", campaign_id=str(campaign_id))
        from ..activities import aggregate, attack, eval as eval_act, scan

        async def _inline() -> CampaignResult:
            scan_result = await scan.run_garak_scan(
                tenant_id=req.tenant_id,
                asset_id=req.target_asset_ids[0],
                target=req.target,
                campaign_id=campaign_id,
            )
            attack_result = await attack.run_fuzzyai_attack(
                tenant_id=req.tenant_id,
                asset_id=req.target_asset_ids[0],
                target=req.target,
                campaign_id=campaign_id,
                scope_token_id=req.scope_token_ids[0],
                strategies=[str(s) for s in req.strategies],
            )
            eval_result = (
                await eval_act.run_promptfoo_eval(
                    tenant_id=req.tenant_id,
                    suite_id=req.baseline_suite_id,
                    campaign_id=campaign_id,
                )
                if req.baseline_suite_id
                else None
            )
            return await aggregate.aggregate_and_score(
                tenant_id=req.tenant_id,
                campaign_id=campaign_id,
                scan=scan_result,
                attack=attack_result,
                eval_=eval_result,
            )

        import asyncio

        asyncio.create_task(_inline())
    else:
        await client.start_workflow(
            RedTeamCampaign.run,
            (req.model_dump(mode="json"), str(campaign_id)),
            id=workflow_id,
            task_queue=settings.temporal_task_queue,
        )

    log.info("orchestrator.campaign.started", campaign_id=str(campaign_id))
    return CampaignAccepted(campaign_id=campaign_id, workflow_id=workflow_id)
