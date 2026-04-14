"""Temporal worker hosting the Red Team Campaign workflow + activities."""

from __future__ import annotations

import asyncio

from temporalio.client import Client
from temporalio.worker import Worker

from aegisai_core.config import settings
from aegisai_core.logging import configure_logging, get_logger

from .activities.aggregate import aggregate_and_score
from .activities.attack import run_fuzzyai_attack
from .activities.eval import run_promptfoo_eval
from .activities.scan import derive_attack_goals, run_garak_scan
from .workflows.redteam_campaign import RedTeamCampaign

log = get_logger(__name__)


async def verify_scope_tokens(payload: dict) -> dict:
    """Placeholder activity — in prod this calls the Secrets Broker + scope verifier."""
    return {"ok": True, "count": len(payload.get("scope_token_ids", []))}


async def main() -> None:
    configure_logging("orchestrator-worker")
    client = await Client.connect(settings.temporal_host, namespace=settings.temporal_namespace)
    worker = Worker(
        client,
        task_queue=settings.temporal_task_queue,
        workflows=[RedTeamCampaign],
        activities=[
            verify_scope_tokens,
            run_garak_scan,
            derive_attack_goals,
            run_fuzzyai_attack,
            run_promptfoo_eval,
            aggregate_and_score,
        ],
    )
    log.info("orchestrator.worker.started", task_queue=settings.temporal_task_queue)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
