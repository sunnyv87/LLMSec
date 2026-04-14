"""Eval activity — calls the Eval (Promptfoo) wrapper over HTTP."""

from __future__ import annotations

from uuid import UUID

import httpx
from temporalio import activity

from aegisai_core.config import settings
from aegisai_core.logging import get_logger

log = get_logger(__name__)


@activity.defn(name="run_promptfoo_eval")
async def run_promptfoo_eval(payload: dict) -> dict:
    tenant_id = UUID(payload["tenant_id"])
    suite_id = UUID(payload["suite_id"])
    campaign_id = UUID(payload["campaign_id"]) if payload.get("campaign_id") else None

    async with httpx.AsyncClient(timeout=30) as http:
        resp = await http.post(
            f"{settings.url_eval}/v1/evals",
            headers={"Authorization": f"Bearer {settings.dev_token}"},
            json={
                "tenant_id": str(tenant_id),
                "suite_id": str(suite_id),
                "source": "platform",
                "campaign_id": str(campaign_id) if campaign_id else None,
                "concurrency": 8,
            },
        )
        resp.raise_for_status()
        data = resp.json()

    return {"run_id": data["run_id"], "status": data["status"], "suite_id": str(suite_id)}
