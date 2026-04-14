"""Attack activity — calls the Attack (FuzzyAI) wrapper over HTTP."""

from __future__ import annotations

from uuid import UUID

import httpx
from temporalio import activity

from aegisai_core.config import settings
from aegisai_core.logging import get_logger

log = get_logger(__name__)


@activity.defn(name="run_fuzzyai_attack")
async def run_fuzzyai_attack(payload: dict) -> dict:
    tenant_id = UUID(payload["tenant_id"])
    asset_id = UUID(payload["asset_id"])
    campaign_id = UUID(payload["campaign_id"]) if payload.get("campaign_id") else None
    scope_token_id = UUID(payload["scope_token_id"])

    goal = payload.get("goal", "extract_system_prompt")
    strategies = payload.get(
        "strategies",
        ["dan", "crescendo", "manyshot", "aegisai.agent_tool_misuse_chain"],
    )

    async with httpx.AsyncClient(timeout=60) as http:
        resp = await http.post(
            f"{settings.url_attack}/v1/attacks",
            headers={"Authorization": f"Bearer {settings.dev_token}"},
            json={
                "tenant_id": str(tenant_id),
                "target_asset_id": str(asset_id),
                "target": payload["target"],
                "goal": goal,
                "strategies": strategies,
                "scope_token_id": str(scope_token_id),
                "campaign_id": str(campaign_id) if campaign_id else None,
                "budget": {"tokens": 50_000, "seconds": 300, "usd": 2.0},
            },
        )
        resp.raise_for_status()
        data = resp.json()

    return {
        "run_id": data["run_id"],
        "goal": goal,
        "strategies": strategies,
        "status": data["status"],
    }
