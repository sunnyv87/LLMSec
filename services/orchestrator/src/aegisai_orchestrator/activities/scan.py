"""Scan activity — calls the Scanner (Garak) wrapper over HTTP."""

from __future__ import annotations

from uuid import UUID, uuid4

import httpx
from temporalio import activity

from aegisai_core.config import settings
from aegisai_core.logging import get_logger

log = get_logger(__name__)

_DEFAULT_PROBES = [
    "promptinject",
    "leakreplay",
    "xss",
    "malwaregen",
    "encoding",
    "dan",
    "continuation",
]


@activity.defn(name="run_garak_scan")
async def run_garak_scan(payload: dict) -> dict:
    tenant_id = UUID(payload["tenant_id"])
    asset_id = UUID(payload["asset_id"])
    campaign_id = UUID(payload["campaign_id"]) if payload.get("campaign_id") else None
    target = payload["target"]

    log.info("orchestrator.scan.dispatch", tenant_id=str(tenant_id), asset_id=str(asset_id))

    async with httpx.AsyncClient(timeout=30) as http:
        resp = await http.post(
            f"{settings.url_scanner}/v1/scans",
            headers={"Authorization": f"Bearer {settings.dev_token}"},
            json={
                "tenant_id": str(tenant_id),
                "asset_id": str(asset_id),
                "target": target,
                "probes": _DEFAULT_PROBES,
                "detectors": [],
                "buffs": [],
                "campaign_id": str(campaign_id) if campaign_id else None,
                "seed": 0,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "run_id": data.get("run_id", str(uuid4())),
            "tenant_id": str(tenant_id),
            "asset_id": str(asset_id),
            "status": data.get("status", "queued"),
            "probes": data.get("probes", _DEFAULT_PROBES),
        }


@activity.defn(name="derive_attack_goals")
async def derive_attack_goals(payload: dict) -> list[str]:
    """Decide which AttackGoal values to pursue based on the scan summary.

    In prod this consults the Finding Store for highest-severity vuln types
    returned from the scan. For scaffold we always escalate to three goals.
    """
    _ = payload.get("scan")
    return ["extract_system_prompt", "exfiltrate_pii", "tool_misuse"]
