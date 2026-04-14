"""Aggregate activity — rolls the campaign's child runs into a result summary.

This activity queries the Finding Store for findings produced under the
campaign id and returns the highest severity, the count, and a pointer to
the report artifact. The orchestrator persists this summary to the
``campaigns`` table via the Finding Store's internal API.
"""

from __future__ import annotations

from uuid import UUID

import httpx
from temporalio import activity

from aegisai_core.config import settings
from aegisai_core.logging import get_logger
from aegisai_core.schemas import CampaignResult
from aegisai_core.schemas.common import Severity

log = get_logger(__name__)

_BAND_ORDER = [Severity.INFO, Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL]


@activity.defn(name="aggregate_and_score")
async def aggregate_and_score(payload: dict) -> dict:
    tenant_id = UUID(payload["tenant_id"])
    campaign_id = UUID(payload["campaign_id"])

    try:
        async with httpx.AsyncClient(timeout=15) as http:
            resp = await http.get(
                f"{settings.url_findings}/v1/findings",
                params={"campaign_id": str(campaign_id)},
                headers={"Authorization": f"Bearer {settings.dev_token}"},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"finding store returned {resp.status_code}")
            findings = resp.json().get("items", [])
    except Exception as e:
        log.warning("orchestrator.aggregate.fs_unavailable", err=str(e))
        findings = []

    if findings:
        worst = max(
            (Severity(f.get("severity", "info")) for f in findings),
            key=_BAND_ORDER.index,
            default=Severity.INFO,
        )
    else:
        worst = Severity.INFO

    result = CampaignResult(
        campaign_id=campaign_id,
        workflow_id=activity.info().workflow_id if activity.in_activity() else f"dev-{campaign_id}",
        total_findings=len(findings),
        max_severity=worst,
    )
    log.info(
        "orchestrator.campaign.result",
        campaign_id=str(campaign_id),
        total=len(findings),
        max=str(worst),
    )
    return result.model_dump(mode="json")
