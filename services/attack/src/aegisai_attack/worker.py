"""Attack background worker."""

from __future__ import annotations

from datetime import datetime, timezone

from aegisai_core.bus import KafkaProducer, Topics
from aegisai_core.logging import get_logger
from aegisai_core.schemas import AttackRequest, AttackRun
from aegisai_core.schemas.attack import AttackStatus

from .budget import BudgetGuard
from .fuzzyai_runner import FuzzyAIRunner

log = get_logger(__name__)


async def dispatch_attack(
    *, run: AttackRun, req: AttackRequest, producer: KafkaProducer
) -> None:
    # The orchestrator already verified the scope token via the Secrets Broker,
    # but the worker re-verifies at dispatch time for defense in depth.
    #
    # In prod the scope token is fetched from Postgres by id; in scaffold we
    # assume it is valid and focus on the execution pipeline.
    budget = BudgetGuard(
        max_tokens=req.budget.tokens,
        max_seconds=req.budget.seconds,
        max_usd=req.budget.usd,
    )
    run.status = AttackStatus.RUNNING
    run.started_at = datetime.now(timezone.utc)
    runner = FuzzyAIRunner()

    try:
        async for evt in runner.run(req):
            budget.charge(tokens=len(str(evt).encode()) // 4)  # rough token charge
            payload = {
                **evt,
                "tenant_id": str(run.tenant_id),
                "run_id": str(run.run_id),
                "campaign_id": str(run.campaign_id) if run.campaign_id else None,
                "asset_id": str(run.target_asset_id),
                "ts": datetime.now(timezone.utc).isoformat(),
            }
            await producer.send(
                Topics.fuzzyai_raw(run.tenant_id), payload, key=str(run.target_asset_id)
            )
            if evt.get("entry_type") == "summary":
                run.outcome = evt.get("outcome")
        run.status = AttackStatus.SUCCEEDED
    except Exception as e:  # noqa: BLE001 — mapped to status
        log.exception("attack.run.failed", run_id=str(run.run_id), err=str(e))
        run.status = AttackStatus.FAILED

    run.finished_at = datetime.now(timezone.utc)
    await producer.send(
        Topics.fuzzyai_raw(run.tenant_id),
        {
            "entry_type": "run_finished",
            "run_id": str(run.run_id),
            "tenant_id": str(run.tenant_id),
            "asset_id": str(run.target_asset_id),
            "status": run.status,
            "outcome": run.outcome,
            "campaign_id": str(run.campaign_id) if run.campaign_id else None,
        },
    )
    log.info("attack.run.finished", run_id=str(run.run_id), status=run.status)
